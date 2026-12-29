# Aggregator - Free Proxy Pool Builder

## Table of Contents
- [Usage Guide](#usage-guide)
- [Quick Start](#quick-start)
- [On-Demand Binaries and Download Customization](#on-demand-binaries-and-download-customization)
- [Configuration Guide](#configuration-guide)
- [Troubleshooting](#troubleshooting)



## Usage Guide

### System Architecture

#### Overall Architecture
```mermaid
graph TB
    subgraph "Process Flow"
        A[Configuration File] --> B[Process Module]
        B --> D[Config Parser]
        D --> D1[Fixed Task Module]
        D --> F[Crawl Module]
        F --> G[Multi-source Crawler Implementations]
        G --> I[GitHub Crawler]
        G --> L[Twitter Crawler]
        G --> J[Google Crawler]
        G --> K[Yandex Crawler]
    end

    subgraph "Common Components"
        M[General Web Crawler]
        H[Telegram Crawler]
        N[Script Plugin Crawler]
        O[Airport Registrar]
        P[Task Executor]
        Q{Need Registration?}
        R[Subscription Fetcher]
        S[Proxy Aggregator]
        T[Clash Core]
        U[Proxy Liveness Testing]
        V[Format Converter]
        W[Push Module]
        X[Storage Backends]
    end

    subgraph "Collect Flow"
        A2[Configuration File] --> C[Collect Module]
        C --> E[Task Assigner]
    end

    subgraph "Storage Services"
        Y[GitHub Gist]
        Z[PasteGG]
        AA[Imperial]
        BB[Local Storage]
        CC[Other Services]
    end

    %% Define connections
    G --> M
    G --> H
    G --> N

    E --> M
    E --> H

    D1 --> P
    M --> P
    H --> P
    I --> P
    L --> P
    J --> P
    K --> P
    N --> P

    P --> Q
    Q -->|Yes| O
    Q -->|No| R
    O --> R

    R --> S
    S --> T
    T --> U
    U --> V
    V --> W
    W --> X

    X --> Y
    X --> Z
    X --> AA
    X --> BB
    X --> CC
```

#### Data Flow Diagram
```mermaid
flowchart TD
    A[Raw Data Sources] --> B[Crawl & Extract]
    B --> C[Subscription Validation]
    C --> D[Proxy Aggregation]
    D --> E[Liveness Testing]
    E --> F[Quality Filtering]
    F --> G[Format Conversion]
    G --> H[Push to Storage]

    subgraph Sources [Data Source Types]
        A1[Telegram Channels<br/>Public Message Crawling]
        A2[GitHub Repositories<br/>Code and Issues Search]
        A3[Search Engines<br/>Google/Yandex Retrieval]
        A4[Airport Websites<br/>Auto Registration]
        A5[Twitter Users<br/>Timeline Crawling]
        A6[General Web<br/>Specified URL Crawling]
        A7[Script Plugins<br/>Custom Logic]
    end

    subgraph Processing [Processing Pipeline]
        B1[Content Parsing<br/>Extract Subscription Links]
        C1[Connectivity Validation<br/>Check Subscription Validity]
        D1[Proxy Parsing<br/>Extract Node Information]
        E1[Clash Testing<br/>Verify Proxy Availability]
        F1[Quality Screening<br/>Latency and Rate Filtering]
        G1[Multi-format Conversion<br/>Adapt to Different Clients]
        H1[Batch Push<br/>Upload to Storage Backends]
    end

    A1 --> B1
    A2 --> B1
    A3 --> B1
    A4 --> B1
    A5 --> B1
    A6 --> B1
    A7 --> B1

    B1 --> C1
    C1 --> D1
    D1 --> E1
    E1 --> F1
    F1 --> G1
    G1 --> H1
```

#### Module Relationships
```mermaid
classDiagram
    class ProcessModule {
        +ProcessConfig config
        +main() Main Entry
        +load_config() Load Configuration
        +execute_tasks() Execute Tasks
    }

    class CrawlModule {
        +batch_crawl() Batch Crawling
        +crawl_telegram() Telegram Crawler
        +crawl_github() GitHub Crawler
        +crawl_google() Google Crawler
        +crawl_yandex() Yandex Crawler
        +crawl_twitter() Twitter Crawler
        +crawl_pages() Page Crawler
        +extract_subscribes() Extract Subscriptions
        +validate() Validate Subscription
        +collect_airport() Collect Airport
    }

    class AirportModule {
        +register() Register Account
        +get_subscribe() Get Subscription
        +order_plan() Order Plan
        +fetch_unused() Fetch Unused
        +parse() Parse Subscription
        +decode() Decode Content
        +check_protocol() Check Protocol
    }

    class ClashModule {
        +generate_config() Generate Config
        +filter_proxies() Filter Proxies
        +verify() Verify Proxy
        +check() Check Connectivity
        +is_mihomo() Check Engine
    }

    class SubconverterModule {
        +get_filename() Get Filename
        +generate_conf() Generate Config
        +convert() Execute Conversion
        +getpath() Get Path
        +CONVERT_TARGETS Supported Formats
    }

    class PushModule {
        +push_to() Push Content
        +push_file() Push File
        +validate() Validate Config
        +filter_push() Filter Push
        +raw_url() Get Raw URL
    }

    class CollectModule {
        +assign() Assign Tasks
        +aggregate() Aggregate Processing
    }

    class WorkflowModule {
        +TaskConfig Task Configuration
    }

    class UtilsModule {
        +http_get() HTTP Request
        +trim() String Processing
        +extract_domain() Domain Extraction
    }

    class LoggerModule {
        +logger Logger Instance
    }

    ProcessModule --> CrawlModule : Invoke Crawling
    ProcessModule --> AirportModule : Invoke Airport
    ProcessModule --> ClashModule : Test Proxies
    ProcessModule --> SubconverterModule : Format Conversion
    ProcessModule --> PushModule : Push Results

    CollectModule --> CrawlModule : Invoke Crawling
    CollectModule --> AirportModule : Invoke Airport
    CollectModule --> WorkflowModule : Use Configuration

    CrawlModule --> AirportModule : Parse Subscription
    CrawlModule --> UtilsModule : Use Utilities
    CrawlModule --> LoggerModule : Log Events

    AirportModule --> SubconverterModule : Subscription Conversion
    AirportModule --> ClashModule : Verify Proxy
    AirportModule --> UtilsModule : Use Utilities

    ClashModule --> UtilsModule : Use Utilities
    PushModule --> UtilsModule : Use Utilities
    PushModule --> LoggerModule : Log Events
```

## Quick Start

### Prerequisites
```bash
# Install Python 3.10+
python --version

# Install required system packages
sudo apt-get update
sudo apt-get install git curl wget
```

### Installation Steps
1. **Clone the repository**
```bash
git clone https://github.com/wzdnzd/aggregator.git
cd aggregator
```
> Git LFS has been removed. A normal clone is all you need.

2. **Install dependencies**
```bash
pip install -r requirements.txt
```

3. **Prepare required binaries (optional)**
mihomo and subconverter are downloaded automatically on first use. To prepare them ahead of time (or into a custom directory), run one of the repository-local wrapper scripts (they invoke the local `subscribe/binaries.py` directly):
```bash
# Linux / macOS / Git Bash
./cmd/download-binaries.sh

# Windows PowerShell
.\cmd\download-binaries.ps1

# Windows CMD
cmd\download-binaries.cmd

# Custom shared destination directory
./cmd/download-binaries.sh --dest /path/to/bin
```
See [On-Demand Binaries and Download Customization](#on-demand-binaries-and-download-customization) for sources, fallbacks and all options.

### Environment Configuration
Create a `.env` file in the project root:
```bash
# Storage configuration
PUSH_TOKEN=your_storage_token_here

# GitHub credentials (optional)
GH_TOKEN=your_github_token
GH_COOKIE=your_github_session_cookie

# Gist configuration (for collect.py)
GIST_PAT=your_github_personal_access_token
GIST_LINK=username/gist_id

# Workflow mode (0: crawl+aggregate, 1: crawl only, 2: aggregate only)
WORKFLOW_MODE=0

SKIP_ALIVE_CHECK=false
SKIP_REMARK=false

# Custom settings
CUSTOMIZE_LINK=https://your-custom-airport-list.com
```

## On-Demand Binaries and Download Customization

### Core Behavior

1. **Local first**: if the target binary already exists, is non-empty and is not a Git LFS pointer file, it is used directly (no size or version checks). Downloads happen only when missing/unusable, with automatic retries and candidate fallback.
2. **Unified names**:
   - mihomo: `mihomo` (Linux/macOS) or `mihomo.exe` (Windows), default `<repo>/clash/`.
   - subconverter: `subconverter` (Linux/macOS) or `subconverter.exe` (Windows), default `<repo>/subconverter/`.
3. **Legacy mihomo rename**: legacy local names such as `clash/clash-windows-amd.exe` or `clash/clash-linux-amd` are **renamed** to `mihomo[.exe]` by default rather than copied.
4. **Priority**: command-line flags > environment variables > built-in defaults. Pass `--force` to re-download even when a usable local binary exists.

### Download Sources and Fallback

#### mihomo

- Default source: [MetaCubeX/mihomo Releases](https://github.com/MetaCubeX/mihomo/releases) (resolves the latest tag via `version.txt` with `releases/latest` redirect fallback, or use `--mihomo-version`).
- Assets: `mihomo-{os}-{arch}-{tag}.gz` (Linux/macOS standard build) and `mihomo-windows-{arch}-{tag}.zip` (Windows). `clash/Country.mmdb` remains tracked in Git.

#### subconverter

Default `--subconverter-sources` order: `extended,asdlok-actions,asdlok-release`:

| Source key | Origin | Platforms | Notes |
| ---------- | ------ | --------- | ----- |
| `extended` | [Aethersailor/SubConverter-Extended](https://github.com/Aethersailor/SubConverter-Extended/releases) | Windows amd64, Linux amd64/arm64/armv7 (**skipped on macOS**) | Preferred. Verifies `SHA256SUMS` when reachable and extracts/copies the full runtime into the subconverter directory. Upstream `Custom_Clash.ini` is left at its default. |
| `asdlok-actions` | [asdlokj1qpi233/subconverter Actions](https://github.com/asdlokj1qpi233/subconverter/actions) | `build.yml` artifacts | Downloads zip via `nightly.link` without any GitHub token. `--gh-proxy` is not applied to `nightly.link`. Automatically falls back if artifacts are expired or `nightly.link` fails. |
| `asdlok-release` | [asdlokj1qpi233/subconverter Releases](https://github.com/asdlokj1qpi233/subconverter/releases) | Prebuilt Linux/macOS/Windows arches | Fallback. `.tar.gz` on Linux/macOS, `.7z` on Windows (extraction tries `py7zr`, `7z`/`7za`, then Windows `tar.exe`). |

- Custom `--subconverter-url` or `--mihomo-url` URLs are tried **first**, then default sources as fallback. For subconverter, combine with `--subconverter-sources none` to forbid default source fallback (mihomo always falls back to its official release if the custom URL fails).
- Extended rejects local file paths in `generate.ini` (`untrusted_source`). During `subconverter.convert`, local intermediate files referenced by `url=` are temporarily served on `127.0.0.1` (random port, in-memory read-only HTTP) and restored afterwards. On Linux, bundled dynamic loaders (`ld-linux-*.so*`) are used automatically when present.

### `cmd/` One-Line Scripts

All scripts live in `cmd/`, resolve `../subscribe/binaries.py` relative to themselves and forward every argument unchanged:

| Shell | One-line command (from repository root) |
| ----- | --------------------------------------- |
| Linux / macOS / Git Bash | `./cmd/download-binaries.sh` or `sh cmd/download-binaries.sh` |
| Windows PowerShell (5.1 / 7+) | `.\cmd\download-binaries.ps1` (or `pwsh -NoLogo -NoProfile -File .\cmd\download-binaries.ps1`) |
| Windows CMD | `cmd\download-binaries.cmd` |

Examples:
```bash
./cmd/download-binaries.sh --only mihomo --mihomo-dir /data/bin
.\cmd\download-binaries.ps1 --only subconverter --subconverter-dir D:\aggregator-sub --gh-proxy https://your-mirror.example
```

### Options and Environment Variables

| Option | Environment variable | Default | Description |
| ------ | -------------------- | ------- | ----------- |
| `--only` | `BINARIES_ONLY` | `all` | Prepare only `all`, `mihomo` or `subconverter` |
| `--dest` | `BINARIES_DEST` | empty | Shared output directory for both components |
| `--mihomo-dir` | `MIHOMO_DIR` | `<repo>/clash` | mihomo output directory |
| `--subconverter-dir` | `SUBCONVERTER_DIR` | `<repo>/subconverter` | subconverter runtime/extraction directory |
| `--gh-proxy` | `GH_PROXY` | empty | Comma-separated GitHub URL prefix mirrors (tried before direct URL; not applied to `nightly.link`) |
| `--proxy` | `DOWNLOAD_PROXY` | system / `HTTPS_PROXY` | HTTP/SOCKS network proxy URL (distinct from URL prefix mirrors) |
| `--mihomo-version` | `MIHOMO_VERSION` | `latest` | mihomo release tag (leading digits get a `v` prefix) |
| `--subconverter-version` | `SUBCONVERTER_VERSION` | `latest` | subconverter release tag for release-based sources |
| `--subconverter-sources` | `SUBCONVERTER_SOURCES` | `extended,asdlok-actions,asdlok-release` | Comma-separated source priority; `none` disables default sources |
| `--mihomo-url` | `MIHOMO_URL` | empty | Custom mihomo URL/template (`{version}`/`{tag}`, `{os}`, `{arch}` placeholders supported) |
| `--subconverter-url` | `SUBCONVERTER_URL` | empty | Custom subconverter archive URL/template (`{version}`/`{tag}`, `{os}`, `{arch}` supported) |
| `--emoji-custom` | `EMOJI_CUSTOM` | auto-detect | Path to custom emoji rules TOML |
| `--force` | `BINARIES_FORCE` | `false` | Re-download even if a usable local binary exists (`1`/`true`/`yes`/`on` for env) |
| `--retries` | `DOWNLOAD_RETRIES` | `4` | Max retries per download URL (exponential backoff; `403`/`404`/`410` skip immediately) |
| `--timeout` | `DOWNLOAD_TIMEOUT` | `60` | Per-request network timeout in seconds |

The `.sh` wrapper also honors `PYTHON_BIN` to select a specific Python interpreter. For Windows `.7z` archives, install `py7zr` or 7-Zip if neither `py7zr`, `7z`/`7za` nor system `tar.exe` can extract them.

### Custom Emoji Rules (Appended, Not Replaced)

- `subconverter/emoji.custom.toml` is tracked in Git and holds the project's tuned rules; other files under `subconverter/` are gitignored.
- Custom rules are **appended** to the upstream `snippets/emoji.toml` on every preparation (both fresh downloads and local reuse) without replacing upstream rules.
- Lookup order: `--emoji-custom` / `EMOJI_CUSTOM` -> `<sub_dir>/emoji.custom.toml` -> `<repo>/subconverter/emoji.custom.toml`.
- The pristine upstream file is cached at `<sub_dir>/.emoji.default.toml`; merging is idempotent (file rewritten only when content changes) and validated with TOML parsing.

### Runtime, CI and Docker

- `collect.py` and `process.py` ensure mihomo is present before liveness checks (falling back to skipping checks if preparation fails). `subconverter.convert` ensures the binary, runtime files, `pref.toml` and emoji rules before converting.
- GitHub Actions workflows run `python3 subscribe/binaries.py` before tasks and cache downloaded binaries per week via `actions/cache@v6`.
- Docker builds pre-download binaries during `docker build` (supports `--build-arg GH_PROXY=<mirror-prefix>`).

### History and Old Clones

Large binaries and legacy `subconverter/` files were removed from Git history, historical tags were deleted, and the `manager` submodule was removed (the separate `proxy-manager` repository itself is unaffected). Existing local clones from before the rewrite should be re-cloned (or backed up and realigned to `origin/main`).

## Configuration Guide

### Configuration File Structure
The main configuration file is located at `subscribe/examples/config.default.json`. Here's the complete structure:

```json
{
    "sites": [...],      // Domain/subscription configurations
    "crawl": {...},        // Crawling settings
    "groups": {...},       // Output group configurations
    "storage": {...}       // Storage backend settings
}
```

### 1. Site Configuration (sites)
Configure specific airport websites or subscription links:

```json
{
    "sites": [
        {
            "name": "example-site",           // Unique identifier
            "subscribe": ["https://sub1.com"],      // Existing subscription URLs, will skip auto-registration if configured
            "domain": "example.com",          // Airport domain, will attempt auto-registration for free plans when sub is empty and domain is valid
            "enable": true,                   // Enable/disable this config
            "rename": "🚀 {name}",           // Rename pattern for proxies
            "include": "regex_pattern",       // Include filter (regex)
            "exclude": "regex_pattern",       // Exclude filter (regex)
            "push_to": ["group1", "group2"], // Target groups
            "ignore_default_exclude": true,                 // Ignore default exclude rules
            "check_alive": true,                 // Enable liveness testing
            "max_rate": 2.5,                 // Max rate multiplier
            "count": 2,                      // Number of accounts to register
            "coupon": "FREECODE",            // Coupon code
            "require_tls": false,                 // Require secure connections
            "renew": {                       // Account renewal settings
                "accounts": [
                    {
                        "email": "user@example.com",
                        "password": "password123",
                        "ticket": {
                            "enable": true,
                            "auto_reset": false,
                            "subject": "Account Issue",
                            "message": "Please help",
                            "level": 1
                        }
                    }
                ],
                "plan_id": 3,
                "package": "free",
                "method": 1,
                "coupon_code": "DISCOUNT",
            }
        }
    ]
}
```

### 2. Crawling Configuration (crawl)

#### 2.1 Global Crawling Settings

```json
{
    "crawl": {
        "enable": true,                    // Enable crawling
        "exclude": "spam|blocked",         // Global exclude pattern
        "max_fails": 5,                    // Max failure threshold
        "include_nodes": true,               // Allow single proxy links
        "persist": {                      // Persistence settings
            "subscribe": "crawledsubs",   // Subscription storage key
            "nodes": "crawledproxies"   // Proxy storage key
        },
        "task": {                         // TaskConfig generation params
            "rename": "🌐 {name}",
            "include": "",
            "exclude": ""
        },

#### 2.2 Telegram Crawler

```json
{
    "telegram": {
            "enable": true,
            "pages": 5,                   // Pages to crawl per channel
            "exclude": "spam|ads",
            "channels": {
                "channel_name": {
                    "include": "subscription|sub",
                    "exclude": "spam",
                    "task": {
                        "rename": "📱 TG-{name}"
                    },
                    "push_to": ["group1"]
                }
            }
        }
    }
}
```

#### 2.3 GitHub Crawler

```json
{
    "github": {
        "enable": true,
        "pages": 2,                       // Search pages
        "push_to": ["free"],
        "exclude": "test|spam",
        "exclude_repos": ["spam-repo"]            // Excluded repositories
    }
}
```

**process.py Environment Variables:**
```bash
# GitHub Cookie (web search)
GH_COOKIE=your_github_session_cookie

# GitHub Token (API search, recommended)
GH_TOKEN=your_github_token
```

#### 2.4 Google/Yandex Search Crawler

```json
{
    "google": {
            "enable": false,              // Disabled by default
            "exclude": "spam",
            "exclude_sites": ["spam.com"],     // Exclude domains
            "qdr": 7,                     // Days to search back
            "limit": 100,                // Max results
            "push_to": ["group1"]
    },
    "yandex": {
        "enable": false,
        "days": 2,                     // Time range (days)
        "pages": 5,                      // Search pages
        "push_to": ["free"]
    }
}
```

#### 2.5 Twitter Crawler

```json
{
    "twitter": {
            "enable": true,
            "users": {
                "username": {
                    "enable": true,
                    "tweets": 30,         // Number of tweets to check
                    "include": "proxy|vpn",
                    "exclude": "spam",
                    "push_to": ["group1"]
                }
            }
        }
    }
}
```

#### 2.6 Custom Page Crawler

```json
{
    "pages": [
            {
                "enable": true,
                "url": "https://example.com/proxies",
                "include": "vmess://|trojan://",
                "exclude": "expired",
                "task": {
                    "rename": "🌍 {name}"
                },
                "push_to": ["group1"]
            }
    ]
}
```

#### 2.7 Script Crawler (Plugin System)

```json
{
    "scripts": [
            {
                "enable": false,
                "plugin": "dynamic",
                "persist": "custom_output",
                "task": {
                    "enable": true,
                    "check_alive": true,
                    "exclude": "spam",
                    "rename": "🔧 {name}",
                    "push_to": ["group1"]
                }
            }
        ]
    }
}
```

### 3. Group Configuration (groups)

Define output groups and format conversion:

```json
{
    "groups": {
        "premium": {                      // Group name
            "emoji": true,                // Add country emojis
            "list_only": true,                 // Generate proxy list
            "targets": {                  // Output formats
                "clash": "premium-clash",     // Storage key for Clash format
                "singbox": "premium-singbox", // Storage key for SingBox format
                "mixed": "premium-v2ray"      // Storage key for mixed format ("v2ray"/"v2rayn" also accepted as aliases of "mixed")
            },
            "regularize": {               // Location regularization
                "enable": false,
                "locate": true,           // Whether to detect node's landing region/country
                "residential": false,     // Whether to detect if node type is residential broadband
                "digits": 2                 // Number of digits to pad node names
            }
        },
        "free": {
            "emoji": true,
            "list_only": false,
            "targets": {
                "clash": "free-clash",
                "mixed": "free-v2ray"
            }
        }
    }
}
```

### 4. Storage Configuration (storage)

#### 4.1 GitHub Gist Storage

```json
{
    "storage": {
        "engine": "gist",
        "items": {
            "premium-clash": {
                "username": "github-username",
                "gist_id": "gist-id",
                "filename": "clash.yaml"
            }
        }
    }
}
```

**Required Environment Variables:**
```bash
PUSH_TOKEN=your_github_personal_access_token
```

#### 4.2 PasteGG Storage

```json
{
    "storage": {
        "engine": "pastegg",
        "base": "https://api.paste.gg",
        "domain": "https://paste.gg",
        "items": {
            "config-name": {
                "username": "username",
                "folder_id": "folder-id",
                "file_id": "file-id"
            }
        }
    }
}
```

**Environment Variables:**
```bash
PUSH_TOKEN=your_pastegg_api_key
```

#### 4.3 Imperial Storage

```json
{
    "storage": {
        "engine": "imperial",
        "base": "https://api.imperialb.in",
        "domain": "https://imperialb.in",
        "items": {
            "config-name": {
                "file_id": "document-id"
            }
        }
    }
}
```

**Environment Variables:**
```bash
PUSH_TOKEN=your_imperial_api_token
```

#### 4.4 Pastefy Storage

```json
{
    "storage": {
        "engine": "pastefy",
        "base": "https://pastefy.app",
        "items": {
            "config-name": {
                "file_id": "paste-id"
            }
        }
    }
}
```

**Environment Variables:**
```bash
PUSH_TOKEN=your_pastefy_api_token
```

#### 4.5 QBin Storage

```json
{
    "storage": {
        "engine": "qbin",
        "base": "https://qbin.me",
        "items": {
            "config-name": {
                "file_id": "file-id",
                "password": "password (optional)",
                "expire": 86400
            }
        }
    }
}
```

**Environment Variables:**
```bash
PUSH_TOKEN=your_qbin_token
```

#### 4.6 EdgeEver Storage

```json
{
    "storage": {
        "engine": "edgeever",
        "base": "https://note.example.com",
        "items": {
            "config-name": {
                "file_id": "resource-id"
            }
        }
    }
}
```

`file_id` must identify an editable text attachment. `domain` optionally sets the public share origin and defaults to `base`. A generated raw URL looks like:

```text
https://note.example.com/share/asset/resource-id/raw
```

**Environment Variables:**
```bash
PUSH_TOKEN=eev_xxxxxxxxxxxxxxxxxxxx
```

The token needs both `read:resources` and `write:resources` scopes. Each update reads the current resource hash and uses ETag-based `If-Match` concurrency control, retrying with fresh metadata after a conflict.

#### 4.7 Local Storage

Configure storage backends for output:

```json
{
    "storage": {
        "engine": "gist",                 // Storage engine type
        "base": "https://api.github.com", // API base URL (optional)
        "domain": "https://github.com",   // Domain URL (optional)
        "items": {                        // Storage configurations
            "premium-clash": {
                "username": "your-username",
                "gist_id": "your-gist-id",
                "filename": "premium-clash.yaml"
            },
            "premium-v2ray": {
                "username": "your-username",
                "gist_id": "your-gist-id",
                "filename": "premium-v2ray.txt"
            },
            "crawledsubs": {              // For persistence
                "username": "your-username",
                "gist_id": "your-gist-id",
                "filename": "subscriptions.json"
            }
        }
    }
}
```

```json
{
    "storage": {
        "engine": "local",
        "items": {
            "config-name": {
                "folder_id": "output",      // Subdirectory
                "file_id": "proxies.yaml"   // Filename
            }
        }
    }
}
```

**Environment Variables:**
```bash
LOCAL_BASEDIR=/path/to/output/directory
```

### Environment Variables Overview

```bash
# Storage related
PUSH_TOKEN=your_storage_token           # Storage service token
LOCAL_BASEDIR=/path/to/local/storage    # Local storage directory

# Configuration file (optional)
SUBSCRIBE_CONF=https://example.com/config.json  # Remote configuration file URL

# GitHub related
GH_TOKEN=your_github_token              # GitHub API Token
GH_COOKIE=your_github_session_cookie    # GitHub Session Cookie
GIST_PAT=your_personal_access_token     # GitHub Personal Access Token
GIST_LINK=username/gist_id              # Gist link (for collect.py)

# Workflow mode
WORKFLOW_MODE=0                         # 0:crawl+aggregate 1:crawl only 2:aggregate only
SKIP_ALIVE_CHECK=false                  # Skip liveness check
SKIP_REMARK=false                       # Skip remark update

# Custom settings
CUSTOMIZE_LINK=https://your-list.com    # Custom airport list URL
```

### Core Modules

#### Process Module (`process.py`)
The main orchestrator that handles the complete workflow:

#### Workflow Sequence
```mermaid
sequenceDiagram
    participant User
    participant Process
    participant Config
    participant Crawl
    participant Clash
    participant Convert
    participant Push

    User->>Process: Run with config
    Process->>Config: Load configuration
    Config-->>Process: Return ProcessConfig
    Process->>Crawl: Execute crawling
    Crawl-->>Process: Return subscriptions
    Process->>Clash: Generate config & test
    Clash-->>Process: Return valid proxies
    Process->>Convert: Convert to formats
    Convert-->>Process: Return converted configs
    Process->>Push: Push to storage
    Push-->>Process: Confirm success
    Process-->>User: Complete
```

#### Command Line Usage
```bash
# Basic usage
python subscribe/process.py -s config.json

# Load from remote URL
python subscribe/process.py -s https://example.com/config.json

# Use environment variable for config
export SUBSCRIBE_CONF=https://example.com/config.json
python subscribe/process.py

# With custom parameters
python subscribe/process.py \
    -s config.json \
    -n 32 \              # 32 threads
    -r 5 \               # 5 retries
    -t 10000 \           # 10s timeout
    --flexible \         # Flexible email registration
    --invisible          # Hide progress bars
```

#### Key Parameters
- `-s, --server`: Configuration file path or URL
- `-n, --num`: Number of threads for processing (default: 64)
- `-r, --retry`: Retry times for failed requests (default: 3)
- `-t, --timeout`: Timeout in milliseconds (default: 5000)
- `-c, --check`: Only check proxy liveness without processing
- `-f, --flexible`: Use Gmail aliases for registration
- `-o, --overwrite`: Exclude remaining proxies from previous runs
- `-i, --invisible`: Hide progress indicators

#### Collect Module (`collect.py`)
Simplified tool for collecting and managing airport subscriptions:

#### Usage Flow
```mermaid
flowchart TD
    A[Start Collection] --> B{Existing Subscriptions?}
    B -->|Yes| C[Load & Validate Existing]
    B -->|No| D[Start Fresh]
    C --> E[Check Expiration]
    D --> F[Crawl Airport Lists]
    E --> G[Merge with New Findings]
    F --> G
    G --> H[Register New Accounts]
    H --> I[Validate All Subscriptions]
    I --> J[Test Proxy Connectivity]
    J --> K[Convert to Formats]
    K --> L[Upload to Storage]
```

#### Command Line Usage
```bash
# Basic collection
python subscribe/collect.py -g username/gist-id -k your-token

# Advanced options
python subscribe/collect.py \
    -g username/gist-id \
    -k your-token \
    -t clash mixed singbox \  # Output formats
    -n 32 \                   # Threads
    -p 10 \                   # Max pages to crawl
    -f 50 \                   # Min remaining traffic (GB)
    -l 168 \                  # Min remaining time (hours)
    --overwrite \             # Overwrite domain list
    --refresh                 # Only refresh existing
```

#### Crawl Module (`crawl.py`)
Handles multi-source crawling and subscription validation:

#### Crawling Sources
1. **Telegram Channels**: Crawls public Telegram channels for subscription links
2. **GitHub**: Searches code and issues for subscription URLs
3. **Google/Yandex**: Search engine crawling for subscription patterns
4. **Twitter**: Crawls user timelines for proxy links
5. **Custom Pages**: Direct page crawling with custom patterns
6. **Scripts**: Custom plugin system for specialized crawling

#### Validation Process
```mermaid
flowchart LR
    A[Raw URL] --> B[Format Check]
    B --> C[Connectivity Test]
    C --> D[Content Validation]
    D --> E[Subscription Info Check]
    E --> F{Valid?}
    F -->|Yes| G[Add to Pool]
    F -->|No| H[Mark as Failed]
    G --> I[Update Success Count]
    H --> J[Update Failure Count]
```

#### Push Module (`push.py`)
Manages output to various storage backends:

#### Storage Backend Architecture
```mermaid
classDiagram
    class PushTo {
        <<abstract>>
        +push_to()
        +validate()
        +filter_push()
        +raw_url()
    }

    class PushToGist {
        +api_address: str
        +method: PATCH
    }

    class PushToPasteGG {
        +api_address: str
        +method: PATCH
    }

    class PushToImperial {
        +api_address: str
        +method: PATCH
    }

    class PushToPastefy {
        +api_address: str
        +method: PUT
    }

    class PushToQBin {
        +api_address: str
        +method: POST
    }

    class PushToEdgeEver {
        +api_address: str
        +method: PUT
    }

    class PushToLocal {
        +method: local
    }

    PushTo <|-- PushToGist
    PushTo <|-- PushToPasteGG
    PushTo <|-- PushToImperial
    PushTo <|-- PushToPastefy
    PushTo <|-- PushToQBin
    PushTo <|-- PushToEdgeEver
    PushTo <|-- PushToLocal
```

### Usage Examples

#### Basic Workflow
1. **Prepare Configuration**
```bash
cp subscribe/examples/config.default.json my-config.json
# Edit my-config.json with your settings
```

2. **Run Processing**
```bash
python subscribe/process.py -s my-config.json
```

3. **Check Results**
The processed configurations will be uploaded to your configured storage backend.

#### Advanced Scenarios

#### Scenario 1: Crawl-Only Mode
```bash
# Set environment variable
export WORKFLOW_MODE=1

# Run crawling only
python subscribe/process.py -s config.json
```

#### Scenario 2: Custom Airport Collection
```bash
# Collect from custom source
python subscribe/collect.py \
    -y https://your-airport-list.com \
    -g username/gist-id \
    -k your-token
```

#### Scenario 3: Scheduled Automation
```bash
#!/bin/bash
# cron-job.sh

# Set environment
export WORKFLOW_MODE=0
export SKIP_ALIVE_CHECK=false

# Run processing
cd /path/to/aggregator
python subscribe/process.py -s my-config.json

# Log results
echo "$(date): Processing completed" >> /var/log/aggregator.log
```

#### Scenario 4: Multi-Group Configuration
```json
{
    "groups": {
        "premium": {
            "targets": {
                "clash": "premium-clash",
                "mixed": "premium-v2ray"
            }
        },
        "free": {
            "targets": {
                "clash": "free-clash"
            }
        },
        "backup": {
            "targets": {
                "singbox": "backup-singbox"
            }
        }
    }
}
```

### Best Practices

#### Performance Optimization
1. **Thread Configuration**
   - Use 32-64 threads for optimal performance
   - Adjust based on your system resources and network capacity

2. **Crawling Efficiency**
   - Enable only necessary crawling sources
   - Use appropriate page limits for Telegram/GitHub crawling
   - Set reasonable timeouts and retry limits

3. **Storage Management**
   - Use appropriate storage backends for your scale
   - Consider local storage for high-frequency updates
   - Implement proper backup strategies

#### Security Considerations
1. **Credential Management**
   - Store sensitive tokens in environment variables
   - Use dedicated service accounts with minimal permissions
   - Regularly rotate access tokens

2. **Network Security**
   - Use HTTPS for all external communications
   - Validate SSL certificates (set `secure: true`)
   - Implement rate limiting to avoid being blocked

3. **Data Privacy**
   - Be mindful of data retention policies
   - Avoid logging sensitive information
   - Respect robots.txt and terms of service

#### Resource Management
1. **Memory Usage**
   - Monitor memory consumption during large crawling operations
   - Use streaming processing for large datasets
   - Implement proper cleanup procedures

2. **Network Resources**
   - Implement exponential backoff for failed requests
   - Use connection pooling where possible
   - Monitor bandwidth usage

3. **Storage Quotas**
   - Monitor storage backend quotas and limits
   - Implement rotation policies for old data
   - Use compression where appropriate

## Troubleshooting

### Common Issues

**Configuration Errors**
```bash
# Error: Invalid configuration
# Solution: Validate JSON syntax
python -m json.tool config.json

# Error: Missing storage configuration
# Solution: Ensure all referenced storage keys exist in storage.items
```

**Network Issues**
```bash
# Error: Connection timeout
# Solution: Increase timeout values
python subscribe/process.py -s config.json -t 15000

# Error: Rate limiting
# Solution: Reduce thread count and add delays
python subscribe/process.py -s config.json -n 16
```

**Storage Issues**
```bash
# Error: Authentication failed
# Solution: Check token validity and permissions
export PUSH_TOKEN=your_valid_token

# Error: Quota exceeded
# Solution: Clean up old files or upgrade storage plan
```

**Binary Download and Conversion Issues**

- Download failures or timeouts: pre-download with a mirror prefix or a network proxy:
  ```bash
  ./cmd/download-binaries.sh --gh-proxy https://your-mirror.example --retries 5
  ./cmd/download-binaries.sh --proxy http://127.0.0.1:7890
  ```
- `asdlok-actions` failures: expected when `nightly.link` errors or upstream artifacts expire; the default chain automatically falls back to `asdlok-release`. You can also pass `--subconverter-sources extended,asdlok-release`.
- Leftover LFS pointer files: remove pointer files from `clash/` and run `./cmd/download-binaries.sh --force`.
- Windows `.7z` extraction errors (fallback source only): run `pip install py7zr` or install 7-Zip, or use `--subconverter-sources extended` (zip).

### Debug and LoggingEnable detailed logging:
```bash
# Set log level
export LOG_LEVEL=DEBUG

# Run with verbose output
python subscribe/process.py -s config.json --invisible=false
```

**Log Analysis**
Check logs for common patterns:
```bash
# Check for failed subscriptions
grep "cannot fetch any proxy" logs/aggregator.log

# Check for storage issues
grep "PushError" logs/aggregator.log

# Check for crawling issues
grep "CrawlError" logs/aggregator.log
```

