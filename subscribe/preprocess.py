# -*- coding: utf-8 -*-

from __future__ import annotations

import base64
import binascii
import html
import json
import re
import urllib.parse
from copy import deepcopy
from dataclasses import dataclass
from typing import Iterator

import yaml

DEFAULT_MAX_BYTES = 4 * 1024 * 1024
DEFAULT_MAX_BLOCKS = 5000
MAX_FULL_YAML_BYTES = 8 * 1024 * 1024

PROTOCOL_SCHEMES = (
    "vmess|vless|trojan|ssr|ss|hysteria2|hysteria|hy2|tuic|snell|anytls|socks5h|socks5|http|https"
)
ENDPOINT_SCHEMES = "socks5h|socks5|http|https"

NODE_LINE_RE = re.compile(rf"(?i)^\s*(?:#+\s*)?(?:{PROTOCOL_SCHEMES})://")
ENDPOINT_LINE_RE = re.compile(rf"(?i)^\s*(?:#+\s*)?(?:{ENDPOINT_SCHEMES})://")
TOP_LEVEL_RE = re.compile(r"^([^\s#][^:]*)\s*:\s*(?:#.*)?$")
TOP_LEVEL_PROXIES_RE = re.compile(r"(?im)^proxies[ \t]*:")

INVALID_YAML_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ufffd\ufffe\uffff]")
YAML_ENTITY_RE = re.compile(r"&(?:#\d+|#x[0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]+);")
YAML_ESCAPED_ENTITY_RE = re.compile(r"\\(?=&(?:#\d+|#x[0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]+);)")
YAML_NODE_START_RE = re.compile(
    r"""^(?P<indent>[ \t]*)-[ \t]+(?:\{|['"]?(?:name|type|server|port|protocol|cipher|uuid|password|network|tls|sni|servername|skip-cert-verify|udp)['"]?[ \t]*:)""",
    re.I,
)
FLOW_NAME_RE = re.compile(
    r"""(?P<lead>[{,]\s*)(?P<key>name|['"]name['"])\s*:\s*(?P<value>[^,}\r\n]+)""",
    re.I | re.M,
)
BLOCK_NAME_RE = re.compile(
    r"""(?P<prefix>^[ \t]*(?:-[ \t]+)?(?:name|['"]name['"]?)[ \t]*:[ \t]*)(?P<value>.*)$""",
    re.I | re.M,
)
_UNQUOTED_IPV6 = re.compile(
    r"(?im)(?P<pre>(?:^|[\s,{])(?:server|ip|ipv6)\s*:\s*)" r'(?P<val>(?![\'"])\S*:\S*)' r"(?P<post>\s*(?:,|\}|$|\n|#))"
)


@dataclass(frozen=True)
class NodeBlock:
    start: int
    end: int
    text: str


def normalize_plain_text(text: str) -> str:
    if not isinstance(text, str) or not text:
        return ""
    text = text.replace("\ufeff", "").replace("\r\n", "\n").replace("\r", "\n")
    return INVALID_YAML_CHAR_RE.sub(" ", text).expandtabs(8)


def quote_unquoted_ipv6(document: str) -> str:
    if not document:
        return ""

    def replacer(match: re.Match[str]) -> str:
        return f'{match.group("pre")}"{match.group("val")}"{match.group("post")}'

    return _UNQUOTED_IPV6.sub(replacer, document)


def has_top_level_proxies(text: str) -> bool:
    return bool(TOP_LEVEL_PROXIES_RE.search(text))


def has_headless_yaml_nodes(text: str) -> bool:
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("%") or line == "---":
            continue
        return bool(YAML_NODE_START_RE.match(raw_line))
    return False


def root_key(line: str) -> str:
    if not line or line[0].isspace() or line.startswith(("-", "#", "%")):
        return ""
    match = TOP_LEVEL_RE.match(line)
    return re.sub(r"[\"']", "", match.group(1).strip()) if match else ""


def _node_payload_line(line: str) -> str:
    stripped = line.strip()
    if not stripped:
        return ""
    if stripped.startswith("#"):
        candidate = re.sub(r"^#+\s*", "", stripped)
        if NODE_LINE_RE.match(candidate):
            return candidate
    return stripped


def _looks_like_http_endpoint(link: str) -> bool:
    try:
        parsed = urllib.parse.urlsplit(link)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            return False
        if parsed.port is not None and not 0 < parsed.port <= 65535:
            return False
        return parsed.path in {"", "/"} and not parsed.query
    except ValueError:
        return False


def _has_node_line_payload(text: str) -> bool:
    for line in text.splitlines():
        if not NODE_LINE_RE.match(line):
            continue
        payload = _node_payload_line(line)
        scheme = re.match(r"(?i)^([a-z][a-z0-9+.-]*)://", payload)
        if not scheme:
            continue
        if scheme.group(1).lower() in {"http", "https"} and not _looks_like_http_endpoint(payload):
            continue
        return True
    return False


def _yaml_scalar_start(output: list[str]) -> bool:
    prefix = "".join(output).rstrip(" \t")
    return not prefix or prefix[-1] in ":,-{["


def _decode_yaml_encoded_names(text: str) -> str:
    def decode_json_name(match: re.Match[str]) -> str:
        value = urllib.parse.unquote(match.group("value")) or "node"
        return f'{match.group("prefix")}{json.dumps(value, ensure_ascii=False)},'

    def quote_percent_line(match: re.Match[str]) -> str:
        value = urllib.parse.unquote(match.group("value").strip("\"'")) or "node"
        escaped = value.replace("'", "''")
        return f'{match.group("indent")}- \'{escaped}\'{match.group("comment")}'

    text = re.sub(
        r'(?P<prefix>"name"\s*:\s*)"(?P<value>%[^"\r\n]*)",',
        decode_json_name,
        text,
        flags=re.I,
    )
    return re.sub(
        r'(?m)^(?P<indent>[ \t]*)-\s+(?P<value>"?%[^"\r\n]*?"?)(?P<comment>[ \t]*(?:#.*)?)$',
        quote_percent_line,
        text,
    )


def _decode_yaml_entity_line(line: str) -> str:
    if "&" not in line:
        return line
    line = YAML_ESCAPED_ENTITY_RE.sub("", line)
    output: list[str] = []
    quote: str | None = None
    quote_from_entity = False
    index = 0
    while index < len(line):
        char = line[index]
        if quote == "'" and char == "'":
            if index + 1 < len(line) and line[index + 1] == "'":
                output.append("''")
                index += 2
                continue
            output.append(char)
            quote, quote_from_entity = None, False
            index += 1
            continue
        if quote == '"' and char == "\\" and index + 1 < len(line):
            output.append(line[index : index + 2])
            index += 2
            continue
        if quote == '"' and char == '"':
            output.append(char)
            quote, quote_from_entity = None, False
            index += 1
            continue
        if quote is None and char in {"'", '"'}:
            if _yaml_scalar_start(output):
                quote, quote_from_entity = char, False
            output.append(char)
            index += 1
            continue
        if char == "&":
            match = YAML_ENTITY_RE.match(line, index)
            if match:
                raw = match.group(0)
                decoded = html.unescape(raw)
                if quote == "'":
                    output.append(decoded.replace("'", "''"))
                    index = match.end()
                    continue
                if quote == '"':
                    if decoded == '"' and quote_from_entity:
                        output.append('"')
                        quote, quote_from_entity = None, False
                    else:
                        output.append(decoded.replace("\\", "\\\\").replace('"', '\\"'))
                    index = match.end()
                    continue
                at_start = _yaml_scalar_start(output)
                if decoded == '"' and at_start:
                    output.append('"')
                    quote, quote_from_entity = '"', True
                elif decoded == "'" and at_start:
                    output.append("'")
                    quote, quote_from_entity = "'", True
                else:
                    output.append(decoded)
                index = match.end()
                continue
        output.append(char)
        index += 1
    return "".join(output)


def _strip_unknown_tag(match: re.Match[str]) -> str:
    prefix = match.group("prefix")
    if prefix and prefix[-1] in ":," and not prefix.endswith((" ", "\t")):
        return prefix + " "
    return prefix


def _yaml_scalar_needs_quote(value: str) -> bool:
    if not value or value[:1] in {'"', "'"}:
        return False
    if value[0] in "-?:,[]{}#&*!|>'\"%@`":
        return True
    if any(char in value for char in "[]{}"):
        return True
    return bool(re.search(r":\s|\s#", value))


def quote_risky_yaml_names(text: str) -> str:
    def quote_flow(match: re.Match[str]) -> str:
        value = match.group("value").strip()
        if not value or value[:1] in {'"', "'"}:
            return match.group(0)
        return f'{match.group("lead")}name: {json.dumps(value, ensure_ascii=False)}'

    def quote_block(match: re.Match[str]) -> str:
        raw = match.group("value")
        body, comment = raw, ""
        if " #" in raw:
            body, tail = raw.split(" #", 1)
            comment = " #" + tail
        value = body.strip()
        if not value or value[:1] in {'"', "'"} or not _yaml_scalar_needs_quote(value):
            return match.group(0)
        return f'{match.group("prefix")}{json.dumps(value, ensure_ascii=False)}{comment}'

    text = FLOW_NAME_RE.sub(quote_flow, text)
    return BLOCK_NAME_RE.sub(quote_block, text)


def clean_yaml_text(text: str) -> str:
    text = normalize_plain_text(text)
    text = "\n".join(_decode_yaml_entity_line(line) for line in text.split("\n"))
    text = _decode_yaml_encoded_names(text)
    text = re.sub(
        r"(?P<prefix>[:,\[{][ \t]*)!<[^>\r\n]+>[ \t]*",
        _strip_unknown_tag,
        text,
    )
    text = re.sub(
        r"(?P<prefix>^[ \t]*-[ \t]*)!<[^>\r\n]+>[ \t]*",
        _strip_unknown_tag,
        text,
        flags=re.M,
    )
    return quote_unquoted_ipv6(quote_risky_yaml_names(text))


def _load_yaml_nodes(text: str) -> tuple[list[dict[str, object]], str]:
    if not text.strip():
        return [], ""
    documents = [text]
    ipv6_fixed = quote_unquoted_ipv6(text)
    if ipv6_fixed != text:
        documents.append(ipv6_fixed)
    first_error = ""
    for document in documents:
        try:
            loaded = yaml.safe_load(document)
        except Exception as exc:
            if not first_error:
                first_error = f"{type(exc).__name__}: {str(exc).splitlines()[0]}"
            continue
        if isinstance(loaded, dict):
            proxies = loaded.get("proxies", [])
            if isinstance(proxies, list):
                return [deepcopy(item) for item in proxies if isinstance(item, dict)], ""
            continue
        if isinstance(loaded, list):
            return [deepcopy(item) for item in loaded if isinstance(item, dict)], ""
    return [], first_error


def render_node_blocks(blocks: list[NodeBlock]) -> str:
    lines = ["proxies:"]
    for block in blocks:
        lines.extend("  " + line if line else "" for line in block.text.splitlines())
    return "\n".join(lines) + "\n"


def iter_yaml_node_blocks(text: str) -> Iterator[NodeBlock]:
    lines = text.splitlines()
    has_proxy_section = has_top_level_proxies(text)
    in_proxies = not has_proxy_section and has_headless_yaml_nodes(text)
    current: list[str] = []
    current_start = 0
    current_indent = 0

    def finish(end_line: int) -> NodeBlock | None:
        nonlocal current, current_start, current_indent
        if not current:
            return None
        normalized: list[str] = []
        for raw_line in current:
            if not raw_line.strip() or raw_line.lstrip().startswith("#"):
                continue
            leading = len(raw_line) - len(raw_line.lstrip(" "))
            normalized.append(raw_line[min(current_indent, leading) :])
        block = NodeBlock(current_start, end_line, "\n".join(normalized)) if normalized else None
        current = []
        current_start = 0
        current_indent = 0
        return block

    for number, line in enumerate(lines, start=1):
        key = root_key(line)
        if key:
            block = finish(number - 1)
            if block:
                yield block
            in_proxies = key == "proxies"
            continue
        if not in_proxies:
            continue
        match = YAML_NODE_START_RE.match(line)
        if match:
            block = finish(number - 1)
            if block:
                yield block
            current_start = number
            current_indent = len(match.group("indent"))
            current = [line]
            continue
        if current:
            leading = len(line) - len(line.lstrip(" "))
            if line.strip() and leading < current_indent:
                block = finish(number - 1)
                if block:
                    yield block
                continue
            current.append(line)
    block = finish(len(lines))
    if block:
        yield block


class _FlowFallback(Exception):
    pass


class _FlowParser:
    def __init__(self, text: str):
        self.text = text
        self.pos = 0

    def parse(self) -> dict[str, object]:
        self._skip_ws()
        value = self._parse_value()
        self._skip_ws()
        if self.pos != len(self.text) or not isinstance(value, dict):
            raise _FlowFallback
        return value

    def _skip_ws(self) -> None:
        while self.pos < len(self.text):
            char = self.text[self.pos]
            if char.isspace():
                self.pos += 1
                continue
            if char == "#":
                while self.pos < len(self.text) and self.text[self.pos] != "\n":
                    self.pos += 1
                continue
            break

    def _parse_value(self) -> object:
        self._skip_ws()
        if self.pos >= len(self.text):
            raise _FlowFallback
        char = self.text[self.pos]
        if char == "{":
            return self._parse_mapping()
        if char == "[":
            return self._parse_sequence()
        if char in {"'", '"'}:
            return self._parse_quoted()
        return self._parse_plain()

    def _parse_key(self) -> str:
        self._skip_ws()
        if self.pos >= len(self.text):
            raise _FlowFallback
        if self.text[self.pos] in {"'", '"'}:
            key = self._parse_quoted()
            if not isinstance(key, str):
                raise _FlowFallback
            return key
        start = self.pos
        while self.pos < len(self.text) and self.text[self.pos] != ":":
            if self.text[self.pos] in "{}[],\n":
                raise _FlowFallback
            self.pos += 1
        if self.pos >= len(self.text):
            raise _FlowFallback
        key = self.text[start : self.pos].strip()
        if not key:
            raise _FlowFallback
        return key

    def _parse_mapping(self) -> dict[str, object]:
        self.pos += 1
        result: dict[str, object] = {}
        self._skip_ws()
        if self.pos < len(self.text) and self.text[self.pos] == "}":
            self.pos += 1
            return result
        while True:
            key = self._parse_key()
            self._skip_ws()
            if self.pos >= len(self.text) or self.text[self.pos] != ":":
                raise _FlowFallback
            self.pos += 1
            self._skip_ws()
            if self.pos < len(self.text) and self.text[self.pos] in ",}":
                value: object = None
            else:
                value = self._parse_value()
            result[key] = value
            self._skip_ws()
            if self.pos >= len(self.text):
                raise _FlowFallback
            char = self.text[self.pos]
            if char == ",":
                self.pos += 1
                self._skip_ws()
                if self.pos < len(self.text) and self.text[self.pos] == "}":
                    self.pos += 1
                    break
                continue
            if char == "}":
                self.pos += 1
                break
            raise _FlowFallback
        return result

    def _parse_sequence(self) -> list[object]:
        self.pos += 1
        result: list[object] = []
        self._skip_ws()
        if self.pos < len(self.text) and self.text[self.pos] == "]":
            self.pos += 1
            return result
        while True:
            result.append(self._parse_value())
            self._skip_ws()
            if self.pos >= len(self.text):
                raise _FlowFallback
            char = self.text[self.pos]
            if char == ",":
                self.pos += 1
                self._skip_ws()
                if self.pos < len(self.text) and self.text[self.pos] == "]":
                    self.pos += 1
                    break
                continue
            if char == "]":
                self.pos += 1
                break
            raise _FlowFallback
        return result

    def _parse_quoted(self) -> str:
        quote = self.text[self.pos]
        start = self.pos
        self.pos += 1
        if quote == '"':
            escaped = False
            while self.pos < len(self.text):
                char = self.text[self.pos]
                if escaped:
                    escaped = False
                    self.pos += 1
                    continue
                if char == "\\":
                    escaped = True
                    self.pos += 1
                    continue
                if char == '"':
                    self.pos += 1
                    token = self.text[start : self.pos]
                    try:
                        value = json.loads(token)
                    except (TypeError, ValueError) as exc:
                        raise _FlowFallback from exc
                    if not isinstance(value, str):
                        raise _FlowFallback
                    return value
                self.pos += 1
            raise _FlowFallback
        value_parts: list[str] = []
        while self.pos < len(self.text):
            char = self.text[self.pos]
            if char == "'":
                if self.pos + 1 < len(self.text) and self.text[self.pos + 1] == "'":
                    value_parts.append("'")
                    self.pos += 2
                    continue
                self.pos += 1
                return "".join(value_parts)
            value_parts.append(char)
            self.pos += 1
        raise _FlowFallback

    def _parse_plain(self) -> object:
        start = self.pos
        while self.pos < len(self.text):
            char = self.text[self.pos]
            if char in ",}]":
                break
            if char in "{[":
                raise _FlowFallback
            if char == "#" and (self.pos == start or self.text[self.pos - 1].isspace()):
                break
            if (
                char == ":"
                and self.pos + 1 < len(self.text)
                and (self.text[self.pos + 1].isspace() or self.text[self.pos + 1] in ",}]")
            ):
                raise _FlowFallback
            self.pos += 1
        value = self.text[start : self.pos].strip()
        if not value:
            return None
        if value[0] in "&*!":
            raise _FlowFallback
        return _coerce_flow_scalar(value)


def _coerce_flow_scalar(value: str) -> object:
    lowered = value.lower()
    if lowered in {"true", "yes", "on"}:
        return True
    if lowered in {"false", "no", "off"}:
        return False
    if lowered in {"null", "~"}:
        return None
    if re.fullmatch(r"[+-]?0b[01_]+", value):
        try:
            return int(value.replace("_", ""), 2)
        except ValueError:
            pass
    if re.fullmatch(r"[+-]?0x[0-9a-fA-F_]+", value):
        try:
            return int(value.replace("_", ""), 16)
        except ValueError:
            pass
    if re.fullmatch(r"[+-]?0[0-7_]+", value) and value.lstrip("+-").replace("_", "") != "0":
        try:
            sign = -1 if value.startswith("-") else 1
            return sign * int(value.lstrip("+-").replace("_", ""), 8)
        except ValueError:
            pass
    if re.fullmatch(r"[+-]?(?:0|[1-9][0-9_]*)", value):
        try:
            return int(value.replace("_", ""))
        except ValueError:
            pass
    if re.fullmatch(r"[+-]?(?:\d+\.\d*|\.\d+)(?:[eE][+-]?\d+)?", value.replace("_", "")):
        try:
            return float(value.replace("_", ""))
        except ValueError:
            pass
    return value


def _quick_json_node(block: NodeBlock) -> dict[str, object] | None:
    text = block.text.strip()
    if not text.startswith("- {"):
        return None
    payload = text[2:].strip()
    if not payload.startswith("{"):
        return None
    try:
        node = json.loads(payload)
    except (TypeError, ValueError):
        try:
            node = _FlowParser(payload).parse()
        except _FlowFallback:
            return None
    return node if isinstance(node, dict) else None


def _chunk_blocks(
    blocks: list[NodeBlock],
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
    max_blocks: int = DEFAULT_MAX_BLOCKS,
) -> Iterator[list[NodeBlock]]:
    current: list[NodeBlock] = []
    size = 0
    for block in blocks:
        line_count = block.text.count("\n") + 1
        block_size = len(block.text.encode("utf-8")) + 2 * line_count + 2
        if current and (len(current) >= max_blocks or size + block_size > max_bytes):
            yield current
            current, size = [], 0
        current.append(block)
        size += block_size
    if current:
        yield current


def protocol_text(text: str) -> tuple[str, str, bool]:
    """Return decoded text, an encoding marker, and whether it is a YAML node payload."""
    has_yaml_payload = has_top_level_proxies(text) or has_headless_yaml_nodes(text)
    if has_yaml_payload or _has_node_line_payload(text):
        return text, "", has_yaml_payload
    compact = re.sub(r"\s+", "", text)
    if len(compact) < 32:
        return text, "", False
    for decoder, validate in ((base64.b64decode, True), (base64.urlsafe_b64decode, False)):
        try:
            padded = compact + "=" * (-len(compact) % 4)
            raw = decoder(padded, validate=True) if validate else decoder(padded)
            decoded = raw.decode("utf-8-sig", errors="ignore").strip()
        except (ValueError, binascii.Error, UnicodeDecodeError):
            continue
        decoded_yaml = has_top_level_proxies(decoded) or has_headless_yaml_nodes(decoded)
        if _has_node_line_payload(decoded) or decoded_yaml:
            return decoded, "base64", decoded_yaml
    return text, "", False


def _protocol_line_blocks(text: str) -> Iterator[NodeBlock]:
    for number, line in enumerate(text.splitlines(), start=1):
        if not NODE_LINE_RE.match(line):
            continue
        payload = _node_payload_line(line)
        if not payload:
            continue
        if re.match(r"(?i)^https?://", payload) and not _looks_like_http_endpoint(payload):
            continue
        yield NodeBlock(number, number, payload)


def _valid_yaml_blocks(blocks: list[NodeBlock]) -> Iterator[NodeBlock]:
    if not blocks:
        return
    if all(_quick_json_node(block) is not None for block in blocks):
        yield from blocks
        return

    rendered = render_node_blocks(blocks)
    nodes, _ = _load_yaml_nodes(rendered)
    if len(nodes) >= len(blocks):
        yield from blocks
        return
    if len(blocks) == 1:
        if nodes or _quick_json_node(blocks[0]) is not None:
            yield blocks[0]
        return

    middle = len(blocks) // 2
    yield from _valid_yaml_blocks(blocks[:middle])
    yield from _valid_yaml_blocks(blocks[middle:])


def _chunk_lines(lines: list[str], max_bytes: int, max_blocks: int) -> Iterator[str]:
    current: list[str] = []
    size = 0
    for line in lines:
        line_size = len(line.encode("utf-8")) + 1
        if current and (len(current) >= max_blocks or size + line_size > max_bytes):
            yield "\n".join(current) + "\n"
            current, size = [], 0
        current.append(line)
        size += line_size
    if current:
        yield "\n".join(current) + "\n"


def _render_block_chunks(
    blocks: list[NodeBlock],
    max_bytes: int,
    max_blocks: int,
) -> list[str]:
    return [
        render_node_blocks(group)
        for group in _chunk_blocks(blocks, max_bytes=max_bytes, max_blocks=max_blocks)
    ]


def _render_node_chunks(
    nodes: list[dict[str, object]],
    max_bytes: int,
    max_blocks: int,
) -> list[str]:
    groups: list[list[dict[str, object]]] = []
    current: list[dict[str, object]] = []
    size = 0
    for node in nodes:
        node_size = len(json.dumps(node, ensure_ascii=False, default=str).encode("utf-8")) + 16
        if current and (len(current) >= max_blocks or size + node_size > max_bytes):
            groups.append(current)
            current, size = [], 0
        current.append(node)
        size += node_size
    if current:
        groups.append(current)

    return [
        yaml.safe_dump(
            {"proxies": group},
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
            width=4096,
        )
        for group in groups
    ]


def _prepare_yaml(text: str, max_bytes: int, max_blocks: int) -> list[str]:
    cleaned = clean_yaml_text(text).strip()
    if not cleaned:
        return []

    size = len(cleaned.encode("utf-8"))
    nodes: list[dict[str, object]] = []
    if size <= MAX_FULL_YAML_BYTES:
        nodes, _ = _load_yaml_nodes(cleaned)

    if nodes:
        if size <= max_bytes and has_top_level_proxies(cleaned):
            return [cleaned]
        blocks = list(iter_yaml_node_blocks(cleaned))
        if blocks and len(blocks) == len(nodes):
            return _render_block_chunks(blocks, max_bytes, max_blocks)
        return _render_node_chunks(nodes, max_bytes, max_blocks)

    blocks = list(iter_yaml_node_blocks(cleaned))
    if not blocks:
        return []
    valid_blocks: list[NodeBlock] = []
    for group in _chunk_blocks(blocks, max_bytes=max_bytes, max_blocks=max_blocks):
        valid_blocks.extend(_valid_yaml_blocks(group))
    return _render_block_chunks(valid_blocks, max_bytes, max_blocks)


def _chunk_plain_text(text: str, max_bytes: int, max_blocks: int) -> list[str]:
    if len(text.encode("utf-8")) <= max_bytes:
        return [text]
    stripped = text.strip()
    if stripped.startswith(("{", "[")) and stripped.endswith(("}", "]")):
        return [text]
    return list(_chunk_lines(text.splitlines(), max_bytes, max_blocks))


def prepare_text(
    text: str,
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
    max_blocks: int = DEFAULT_MAX_BLOCKS,
) -> list[str]:
    """Clean subscription text and split it into decode-safe YAML/protocol chunks."""
    if not isinstance(text, str) or not text.strip():
        return []
    if max_bytes <= 0 or max_blocks <= 0:
        raise ValueError("max_bytes and max_blocks must be positive")

    document = normalize_plain_text(text).strip()
    if not document:
        return []

    document, _, is_yaml = protocol_text(document)
    document = normalize_plain_text(document).strip()
    if not document:
        return []

    if is_yaml or has_top_level_proxies(document) or has_headless_yaml_nodes(document):
        return _prepare_yaml(document, max_bytes, max_blocks)

    line_blocks = list(_protocol_line_blocks(document))
    if line_blocks:
        return list(
            _chunk_lines(
                [block.text for block in line_blocks],
                max_bytes,
                max_blocks,
            )
        )
    return _chunk_plain_text(document, max_bytes, max_blocks)


__all__ = ["prepare_text"]
