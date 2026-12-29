# Aggregator - 完整使用文档

## 📋 目录
- [使用指南](#使用指南)
- [快速开始](#快速开始)
- [按需二进制与下载定制](#按需二进制与下载定制)
- [配置详解](#配置详解)
- [故障排除](#故障排除)


## 使用指南

### 系统架构
```mermaid
graph TB
    subgraph "处理流程"
        A[配置文件] --> B[处理模块]
        B --> D[配置解析器]
        D --> D1[固定任务模块]
        D --> F[爬虫模块]
        F --> G[多源爬虫实现]
        G --> I[GitHub 爬虫]
        G --> L[Twitter 爬虫]
        G --> J[Google 爬虫]
        G --> K[Yandex 爬虫]
    end

    subgraph "通用组件"
        M[通用网页爬虫]
        H[Telegram 爬虫]
        N[脚本插件爬虫]
        O[机场注册器]
        P[任务执行器]
        Q{需要注册?}
        R[订阅获取器]
        S[代理聚合器]
        T[Clash 内核]
        U[代理活性测试]
        V[格式转换器]
        W[推送模块]
        X[存储后端]
    end

    subgraph "收集流程"
        A2[配置文件] --> C[收集模块]
        C --> E[任务分配器]
    end
    
    subgraph "存储服务"
        Y[GitHub Gist]
        Z[PasteGG]
        AA[Imperial]
        BB[本地存储]
        CC[其他服务]
    end

    %% 定义连接关系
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
    Q -->|是| O
    Q -->|否| R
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

#### 数据流图
```mermaid
flowchart TD
    A[原始数据源] --> B[爬取与提取]
    B --> C[订阅验证]
    C --> D[代理聚合]
    D --> E[活性测试]
    E --> F[质量过滤]
    F --> G[格式转换]
    G --> H[推送存储]
    
    subgraph Sources [数据源类型]
        A1[Telegram 频道<br/>公共消息爬取]
        A2[GitHub 仓库<br/>代码和Issues搜索]
        A3[搜索引擎<br/>Google/Yandex检索]
        A4[机场网站<br/>自动注册获取]
        A5[Twitter 用户<br/>时间线爬取]
        A6[通用网页<br/>指定URL爬取]
        A7[脚本插件<br/>自定义逻辑]
    end
    
    subgraph Processing [处理流程]
        B1[内容解析<br/>提取订阅链接]
        C1[连通性验证<br/>检查订阅有效性]
        D1[代理解析<br/>提取节点信息]
        E1[Clash测试<br/>验证代理可用性]
        F1[质量筛选<br/>延迟和倍率过滤]
        G1[多格式转换<br/>适配不同客户端]
        H1[批量推送<br/>上传到存储后端]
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

#### 模块关系图
```mermaid
classDiagram
    class ProcessModule {
        +ProcessConfig config
        +main() 主入口
        +load_config() 加载配置
        +execute_tasks() 执行任务
    }
    
    class CrawlModule {
        +batch_crawl() 批量爬取
        +crawl_telegram() TG爬虫
        +crawl_github() GitHub爬虫
        +crawl_google() Google爬虫
        +crawl_yandex() Yandex爬虫
        +crawl_twitter() Twitter爬虫
        +crawl_pages() 页面爬虫
        +extract_subscribes() 提取订阅
        +validate() 验证订阅
        +collect_airport() 收集机场
    }
    
    class AirportModule {
        +register() 注册账号
        +get_subscribe() 获取订阅
        +order_plan() 订购套餐
        +fetch_unused() 获取未使用
        +parse() 解析订阅
        +decode() 解码内容
        +check_protocol() 检查协议
    }
    
    class ClashModule {
        +generate_config() 生成配置
        +filter_proxies() 过滤代理
        +verify() 验证代理
        +check() 检查连通性
        +is_mihomo() 检查引擎
    }
    
    class SubconverterModule {
        +get_filename() 获取文件名
        +generate_conf() 生成配置
        +convert() 执行转换
        +getpath() 获取路径
        +CONVERT_TARGETS 支持格式
    }
    
    class PushModule {
        +push_to() 推送内容
        +push_file() 推送文件
        +validate() 验证配置
        +filter_push() 过滤推送
        +raw_url() 获取原始URL
    }
    
    class CollectModule {
        +assign() 分配任务
        +aggregate() 聚合处理
    }
    
    class WorkflowModule {
        +TaskConfig 任务配置
    }
    
    class UtilsModule {
        +http_get() HTTP请求
        +trim() 字符串处理
        +extract_domain() 域名提取
    }
    
    class LoggerModule {
        +logger 日志记录器
    }
    
    ProcessModule --> CrawlModule : 调用爬取
    ProcessModule --> AirportModule : 调用机场
    ProcessModule --> ClashModule : 测试代理
    ProcessModule --> SubconverterModule : 格式转换
    ProcessModule --> PushModule : 推送结果
    
    CollectModule --> CrawlModule : 调用爬取
    CollectModule --> AirportModule : 调用机场
    CollectModule --> WorkflowModule : 使用配置
    
    CrawlModule --> AirportModule : 解析订阅
    CrawlModule --> UtilsModule : 使用工具
    CrawlModule --> LoggerModule : 记录日志
    
    AirportModule --> SubconverterModule : 订阅转换
    AirportModule --> ClashModule : 验证代理
    AirportModule --> UtilsModule : 使用工具
    
    ClashModule --> UtilsModule : 使用工具
    PushModule --> UtilsModule : 使用工具
    PushModule --> LoggerModule : 记录日志
```

## 快速开始

### 系统要求
- **Python**: 3.10 或更高版本
- **操作系统**: Windows、Linux、macOS
- **网络**: 稳定的互联网连接
- **存储**: 至少 100MB 可用空间

### 安装步骤

#### 1. 获取项目
```bash
git clone https://github.com/wzdnzd/aggregator.git
cd aggregator
```

#### 2. 安装依赖
```bash
# 使用 pip 安装
pip install -r requirements.txt

# 或使用 conda
conda install --file requirements.txt
```

#### 3. 准备二进制文件（可选）
mihomo 和 subconverter 默认在首次使用时按需下载；如需提前下载到指定目录，可直接运行仓库内的一键脚本（脚本直接调用本地 `subscribe/binaries.py`）：

```bash
# Linux / macOS / Git Bash
./cmd/download-binaries.sh

# Windows PowerShell
.\cmd\download-binaries.ps1

# Windows CMD
cmd\download-binaries.cmd

# 指定统一输出目录（所有脚本均支持透传参数）
./cmd/download-binaries.sh --dest /path/to/bin
```
详见下文 [按需二进制与下载定制](#按需二进制与下载定制)。

#### 4. 验证安装
```bash
# 检查 Python 版本
python --version

# 测试导入
python -c "import yaml, requests; print('依赖安装成功')"
```


### 获取 GitHub 令牌

1. 访问 [GitHub Settings > Personal Access Tokens](https://github.com/settings/tokens)
2. 点击 "Generate new token (classic)"
3. 设置权限：
   - `gist` - 创建和编辑 Gist
   - `repo` - 访问仓库（如需要）
4. 复制生成的 token

### 程序入口

#### process.py - 完整功能版本

**功能特点**：
- 支持复杂的配置文件
- 多源爬取和聚合
- 自定义过滤规则
- 多分组输出管理
- 支持所有存储后端

**使用方法**：
```bash
python subscribe/process.py [选项]
```

**配置加载方式**：
- 本地文件：`-s config.json`
- 远程URL：`-s https://example.com/config.json`
- 环境变量：`export SUBSCRIBE_CONF=https://example.com/config.json`

**主要参数**：
```bash
-s, --server CONFIG_FILE    # 配置文件路径（必需）
-n, --num THREADS          # 线程数（默认：64）
-r, --retry COUNT           # 重试次数（默认：3）
-t, --timeout MS            # 超时时间毫秒（默认：5000）
-c, --check                 # 仅检查代理活性
-f, --flexible              # 灵活邮箱注册模式
-o, --overwrite             # 排除剩余代理
-i, --invisible             # 隐藏进度条
-e, --environment FILE      # 环境文件（默认：.env）
-u, --url URL               # 测试URL（默认：Google 204）
```

**使用示例**：
```bash
# 基本使用
python subscribe/process.py -s config.json

# 从远程URL加载配置
python subscribe/process.py -s https://example.com/config.json

# 使用环境变量指定配置
export SUBSCRIBE_CONF=https://example.com/config.json
python subscribe/process.py

# 高性能模式
python subscribe/process.py -s config.json -n 128 -t 10000

# 仅检查模式
python subscribe/process.py -s config.json --check

# 灵活注册模式
python subscribe/process.py -s config.json --flexible
```

**process.py 专用环境变量**：
```bash
# 核心配置（必需）
PUSH_TOKEN=your_storage_token           # 存储服务令牌

# 配置文件（可选）
SUBSCRIBE_CONF=https://example.com/config.json  # 远程配置文件URL

# 工作模式控制
WORKFLOW_MODE=0                         # 0:爬取+聚合 1:仅爬取 2:仅聚合
SKIP_ALIVE_CHECK=false                  # 跳过代理活性检查
SKIP_REMARK=false                       # 跳过备注更新

# GitHub 爬虫（可选）
GH_TOKEN=your_github_token              # GitHub API 令牌（推荐）
GH_COOKIE=your_github_session_cookie    # GitHub 会话 Cookie

# 本地存储（可选）
LOCAL_BASEDIR=/path/to/output           # 本地存储基础目录
```

---

#### collect.py - 简化收集版本

**功能特点**：
- 自动收集机场网站
- 简化的命令行操作
- 直接上传到 GitHub Gist
- 适合个人快速使用

**使用方法**：
```bash
python subscribe/collect.py [选项]
```

**主要参数**：
```bash
-g, --gist USER/GIST_ID     # GitHub Gist 信息（必需）
-k, --key TOKEN             # GitHub 个人访问令牌（必需）
-t, --targets FORMAT...     # 输出格式（默认：clash mixed singbox；v2ray/v2rayn 作为 mixed 别名可用）
-n, --num THREADS           # 线程数（默认：64）
-p, --pages COUNT           # 爬取页数（默认：无限制）
-f, --flow GB               # 最小剩余流量（GB）
-l, --life HOURS            # 最小剩余时间（小时）
-d, --delay MS              # 最大延迟（默认：5000ms）
-o, --overwrite             # 覆盖域名列表
-r, --refresh               # 仅刷新现有订阅
-s, --skip                  # 跳过可用性检查
-c, --skip-captcha                 # 丢弃需要人机验证的站点
-e, --easygoing             # 宽松注册模式
-a, --all                   # 生成完整 Clash 配置
-v, --ignore-default-filters               # 忽略默认过滤规则
-i, --invisible             # 隐藏进度条
-y, --custom-sites URL          # 自定义机场列表URL
-u, --url URL               # 测试URL
```

**使用示例**：
```bash
# 基本收集
python subscribe/collect.py -g username/gist_id -k your_token

# 指定输出格式（v2ray 也可填写，会自动映射为 mixed）
python subscribe/collect.py -g username/gist_id -k your_token -t clash mixed

# 高质量过滤
python subscribe/collect.py -g username/gist_id -k your_token -f 50 -l 168

# 快速模式（跳过检查）
python subscribe/collect.py -g username/gist_id -k your_token --skip

# 仅刷新现有订阅
python subscribe/collect.py -g username/gist_id -k your_token --refresh

# 使用自定义机场列表
python subscribe/collect.py -g username/gist_id -k your_token -y https://example.com/list.txt
```

**collect.py 专用环境变量**：
```bash
# 核心配置（必需）
GIST_PAT=your_github_token              # GitHub 个人访问令牌
GIST_LINK=username/gist_id              # 默认 Gist 信息

# 可选配置
CUSTOMIZE_LINK=https://example.com      # 自定义机场列表URL
```

**输出格式支持**：
- 标准 `target` 列表：`clash`、`singbox`、`mixed`、`clashr`、`quan`、`quanx`、`loon`、`ss`、`sssub`、`ssd`、`ssr`、`surfboard`、`surge`
- 别名：`v2ray` 和 `v2rayn` 仍可在命令行或配置文件中填写，二者均自动映射为 `mixed`

---

#### 两种方式对比

| 特性       | process.py         | collect.py         |
| ---------- | ------------------ | ------------------ |
| 配置复杂度 | 高（需要配置文件） | 低（命令行参数）   |
| 功能完整性 | 完整               | 基础               |
| 自定义程度 | 高                 | 中等               |
| 学习成本   | 高                 | 低                 |
| 适用场景   | 复杂需求、定制化   | 个人使用、快速收集 |
| 存储后端   | 支持所有           | 仅 GitHub Gist     |
| 爬取源     | 可配置所有源       | 自动收集机场       |

## 按需二进制与下载定制

### 基本原则

1. **本地优先**：只要目标二进制文件存在、非空且不是 Git LFS 指针文件，就直接使用本地文件（不校验文件大小或版本号）。只有缺失或不可用时才会下载；下载失败会自动重试并切换候选源。
2. **统一命名**：
   - mihomo：Linux / macOS 为 `mihomo`，Windows 为 `mihomo.exe`，默认位于 `<仓库>/clash/`。
   - subconverter：Linux / macOS 为 `subconverter`，Windows 为 `subconverter.exe`，默认位于 `<仓库>/subconverter/`。
3. **旧命名自动重命名**：本地存在旧命名的 mihomo（如 `clash/clash-windows-amd.exe`、`clash/clash-linux-amd`、`clash/clash-darwin-arm` 或 `clash/clash-windows.exe` 等）时，默认**重命名**为新名字 `mihomo[.exe]`，不复制、不保留旧文件。
4. **幂等与并发安全**：下载在临时目录完成并校验后再落位；进程内锁与跨进程文件锁避免并发重复下载或写坏文件。可用 `--force` 强制重新下载。
5. **配置优先级**：命令行参数 > 环境变量 > 默认值。

### 下载源与回退顺序

#### mihomo

- 默认从 [MetaCubeX/mihomo Releases](https://github.com/MetaCubeX/mihomo/releases) 下载最新版本（先读取 `version.txt` 解析 tag，失败再回退 `releases/latest` 重定向解析；也支持 `--mihomo-version` 指定 tag）。
- 资产命名：`mihomo-{os}-{arch}-{tag}.gz`（Linux/macOS 标准版）或 `mihomo-windows-{arch}-{tag}.zip`（Windows）。
- `clash/Country.mmdb` 继续随仓库分发，不受影响。

#### subconverter

按 `--subconverter-sources` 指定的顺序依次尝试，默认顺序为 `extended,asdlok-actions,asdlok-release`：

| 源标识 | 来源 | 支持平台 | 说明 |
| ------ | ---- | -------- | ---- |
| `extended` | [Aethersailor/SubConverter-Extended](https://github.com/Aethersailor/SubConverter-Extended/releases) | Windows amd64、Linux amd64/arm64/armv7（**跳过 macOS**） | 首选；下载后校验 `SHA256SUMS`（校验文件不可达时跳过校验并告警），完整解压拷贝到 `subconverter/` 目录；默认 `Custom_Clash.ini` 保持上游默认不做修改 |
| `asdlok-actions` | [asdlokj1qpi233/subconverter Actions](https://github.com/asdlokj1qpi233/subconverter/actions) | `build.yml` 产出的各平台 artifact | 通过 `nightly.link` 直接下载 zip，**不使用也不需要 GitHub Token**；`--gh-proxy` 不会套用到 `nightly.link`。上游 artifact 有保留期限或 `nightly.link` 故障时自动回退下一源 |
| `asdlok-release` | [asdlokj1qpi233/subconverter Releases](https://github.com/asdlokj1qpi233/subconverter/releases) | Linux / macOS / Windows 各预编译架构 | 兜底源；Linux/macOS 为 `.tar.gz`，Windows 为 `.7z`（解压依次尝试 `py7zr`、系统 `7z`/`7za`、Windows 自带 `tar.exe`） |

- macOS 平台会自动跳过 `extended`，优先尝试 `asdlok-actions`，再回退 `asdlok-release`。
- 指定 `--subconverter-url` 或 `--mihomo-url` 后，自定义地址会**优先尝试**；失败后会继续尝试默认源以保证下载成功。如需 subconverter **只使用自定义地址而不回退**，加上 `--subconverter-sources none` 即可（mihomo 自定义地址失败时始终回退官方默认 release）。
- 转换兼容性：Extended 默认拒绝以本地文件路径作为 `url=` 输入（`untrusted_source`），项目会在调用 `convert` 时自动把本地中间文件临时映射到 `127.0.0.1` 随机端口的只读内存 HTTP 地址，转换结束自动恢复 `generate.ini`，无需手动干预。Linux 下若包内附带动态加载器（`ld-linux-*.so*`），运行时会自动通过加载器及库路径启动，以适配不同发行版的 glibc。

### `cmd/` 一行命令脚本

三个脚本都位于 `cmd/` 下，**只调用本仓库本地的 `subscribe/binaries.py`**（相对脚本目录定位 `../subscribe/binaries.py`），并将所有参数原样透传：

| 环境 | 一行命令（在仓库根目录执行） |
| ---- | ---------------------------- |
| Linux / macOS / Git Bash | `./cmd/download-binaries.sh` 或 `sh cmd/download-binaries.sh` |
| Windows PowerShell（5.1 / 7+） | `.\cmd\download-binaries.ps1`（或 `pwsh -NoLogo -NoProfile -File .\cmd\download-binaries.ps1`） |
| Windows CMD | `cmd\download-binaries.cmd` |

常用示例：

```bash
# 全部准备到默认目录（clash/ 与 subconverter/）
./cmd/download-binaries.sh

# 只准备 mihomo，并指定输出目录
./cmd/download-binaries.sh --only mihomo --mihomo-dir /data/bin
```

PowerShell 下指定目录与镜像示例：

```powershell
.\cmd\download-binaries.ps1 --only subconverter --subconverter-dir D:\aggregator-sub --gh-proxy https://your-mirror.example --emoji-custom D:\my-emoji.toml
```

### 参数与环境变量

| 参数 | 环境变量 | 默认值 | 说明 |
| ---- | -------- | ------ | ---- |
| `--only` | `BINARIES_ONLY` | `all` | 只准备指定组件：`all` / `mihomo` / `subconverter` |
| `--dest` | `BINARIES_DEST` | 空 | 两个组件共用的输出目录（会被下面的单独目录参数覆盖） |
| `--mihomo-dir` | `MIHOMO_DIR` | `<仓库>/clash` | mihomo 输出目录 |
| `--subconverter-dir` | `SUBCONVERTER_DIR` | `<仓库>/subconverter` | subconverter 输出与运行目录（完整解压到此目录） |
| `--gh-proxy` | `GH_PROXY` | 空 | GitHub 下载 URL 前缀镜像，支持逗号分隔多个，优先镜像、失败回退直连；不作用于 `nightly.link` |
| `--proxy` | `DOWNLOAD_PROXY` | 系统 / `HTTPS_PROXY` | HTTP/SOCKS 网络代理地址，请求通过该代理发出（与 `--gh-proxy` 镜像前缀机制不同） |
| `--mihomo-version` | `MIHOMO_VERSION` | `latest` | mihomo 版本 tag（如 `v1.19.36`，纯数字开头会自动补 `v`） |
| `--subconverter-version` | `SUBCONVERTER_VERSION` | `latest` | subconverter release tag（作用于 release 类源） |
| `--subconverter-sources` | `SUBCONVERTER_SOURCES` | `extended,asdlok-actions,asdlok-release` | subconverter 源优先级列表（逗号分隔）；传 `none` 表示不使用任何默认源 |
| `--mihomo-url` | `MIHOMO_URL` | 空 | 自定义 mihomo 下载地址或模板（支持 `{version}`/`{tag}`、`{os}`、`{arch}` 占位符）；失败后回退官方默认源 |
| `--subconverter-url` | `SUBCONVERTER_URL` | 空 | 自定义 subconverter 包地址或模板（支持 `{version}`/`{tag}`、`{os}`、`{arch}`）；失败后再按 `--subconverter-sources` 回退，配合 `--subconverter-sources none` 可只使用此地址 |
| `--emoji-custom` | `EMOJI_CUSTOM` | 自动探测 | 自定义 emoji 规则 TOML 文件路径 |
| `--force` | `BINARIES_FORCE` | `false` | 即使本地已有可用二进制也强制重新下载（环境变量用 `1`/`true`/`yes`/`on`） |
| `--retries` | `DOWNLOAD_RETRIES` | `4` | 单个下载 URL 失败后的最大重试次数（指数退避；`403`/`404`/`410` 不重试直接换下一候选） |
| `--timeout` | `DOWNLOAD_TIMEOUT` | `60` | 单次网络请求超时秒数 |

另外，`.sh` 脚本支持通过 `PYTHON_BIN` 指定 Python 解释器（默认自动检测可运行的 `python3` 或 `python`）。

### 自定义 Emoji 规则（追加而非替换）

- `subconverter/emoji.custom.toml` 已随仓库跟踪（原项目的特调规则完整保存在此），`subconverter/` 目录下的其余运行时文件均被 `.gitignore` 忽略。
- 每次确保 subconverter 可用时（无论是本地已有还是刚下载），都会把自定义规则**追加**到上游默认的 `snippets/emoji.toml` 后面，**不会整文件覆盖上游默认规则**。
- 自定义文件查找优先级：
  1. 参数或环境变量显式指定的 `--emoji-custom` / `EMOJI_CUSTOM`；
  2. subconverter 运行目录下的 `emoji.custom.toml`（例如通过 `--subconverter-dir` 指定的目录）；
  3. 仓库自带的 `<仓库>/subconverter/emoji.custom.toml`。
- 上游默认内容缓存在 `<sub_dir>/.emoji.default.toml`，因此合并可重复执行且幂等（内容未变化时不会重写 `snippets/emoji.toml`）。合并结果会通过 TOML 语法校验，格式错误会直接报错提示。自定义文件格式与 `snippets/emoji.toml` 相同（`[[emoji]]` 下写 `match` 正则和 `emoji` 字符串）。

### 运行期按需下载与 CI / Docker

- `collect.py` / `process.py` 在活性检测前会调用 `ensure_mihomo`（默认目录 `clash/`）；若准备失败，按降级策略跳过活性检测而不是直接崩溃。`subconverter.convert` 会在转换前调用 `subconverter_command` 确保二进制、完整运行文件、`pref.toml` 和 emoji 规则就绪。
- GitHub Actions 流水线在任务前执行 `python3 subscribe/binaries.py` 预下载，并用 `actions/cache@v6` 按周缓存二进制与 subconverter 运行时，减少每次拉取开销。
- Docker 构建阶段默认执行 `python subscribe/binaries.py` 预下载（可通过 `docker build --build-arg GH_PROXY=<镜像前缀> ...` 指定镜像加速）。

### 历史与旧克隆说明

仓库已重写历史以彻底剥离旧二进制和旧 `subconverter/` 目录，并删除了全部历史 tag。旧本地克隆与新历史不兼容，建议重新 `git clone`；若想保留旧克隆，请先备份未推送提交后再对齐远端 `main`。

## 配置详解

配置文件是 `process.py` 的核心，位于 `subscribe/examples/config.default.json`。

### 配置文件结构概览

```json
{
    "sites": [...],        // 机场域名和订阅配置
    "crawl": {...},        // 爬虫设置和数据源配置
    "groups": {...},       // 输出分组和格式转换
    "storage": {...}       // 存储后端配置
}
```

### 1. 站点配置 (sites)

配置机场网站和订阅链接，支持自动注册和订阅管理。

#### 基本配置项

| 配置项    | 类型    | 必需性 | 默认值 | 说明                                                    |
| --------- | ------- | ------ | ------ | ------------------------------------------------------- |
| `name`    | string  | 必需   | `""`   | 机场唯一标识符，用于日志和命名                          |
| `subscribe`     | array   | 可选   | `[]`   | 已有订阅链接列表，配置后将跳过自动注册                  |
| `domain`  | string  | 条件   | `""`   | 机场域名，当 `subscribe` 为空时必需，用于自动注册获取免费套餐 |
| `enable`  | boolean | 可选   | `true` | 是否启用此配置                                          |
| `push_to` | array   | 必需   | `[]`   | 推送到的分组名称列表，不能为空                          |

#### 过滤和重命名

| 配置项     | 类型    | 必需性 | 默认值 | 说明                                 |
| ---------- | ------- | ------ | ------ | ------------------------------------ |
| `rename`   | string  | 可选   | `""`   | 节点重命名规则，支持 `{name}` 占位符 |
| `include`  | string  | 可选   | `""`   | 包含过滤器，正则表达式               |
| `exclude`  | string  | 可选   | `""`   | 排除过滤器，正则表达式               |
| `ignore_default_exclude` | boolean | 可选   | `true` | 是否忽略默认排除规则                 |

#### 质量控制

| 配置项     | 类型    | 必需性 | 默认值  | 说明                             |
| ---------- | ------- | ------ | ------- | -------------------------------- |
| `check_alive` | boolean | 可选   | `true`  | 是否进行活性测试                 |
| `rate`     | number  | 可选   | `2.5`   | 最大倍率，超过此值的节点将被丢弃 |
| `require_tls`   | boolean | 可选   | `false` | 是否要求安全连接（验证SSL证书）  |

#### 注册配置

| 配置项   | 类型   | 必需性 | 默认值 | 说明                     |
| -------- | ------ | ------ | ------ | ------------------------ |
| `count`  | number | 可选   | `2`    | 自动注册账号数量（1-10） |
| `coupon` | string | 可选   | `""`   | 注册时使用的优惠码       |

#### 高级配置 (renew)

用于配置已有账号的续费和管理：

```json
{
    "renew": {
        "accounts": [                   // 账号列表
            {
                "email": "user@example.com",     // 登录邮箱
                "password": "password123",         // 登录密码
                "ticket": {                      // 工单配置
                    "enable": true,              // 是否启用工单
                    "auto_reset": false,          // 是否自动重置
                    "subject": "账号问题",       // 工单标题
                    "message": "请协助处理",     // 工单内容
                    "level": 1                   // 工单等级（1-3）
                }
            }
        ],
        "plan_id": 3,                   // 套餐ID
        "package": "免费套餐",          // 套餐名称
        "method": 1,                    // 支付方式
        "coupon_code": "NEWUSER",       // 续费优惠码
    }
}
```

#### 完整示例

```json
{
    "sites": [
        {
            "name": "example-airport",
            "subscribe": ["https://example.com/api/v1/client/subscribe?token=abc123"],
            "domain": "example.com",
            "enable": true,
            "rename": "🚀 {name}",
            "include": "香港|新加坡|美国",
            "exclude": "过期|失效|测试",
            "push_to": ["premium", "backup"],
            "ignore_default_exclude": true,
            "check_alive": true,
            "max_rate": 2.0,
            "count": 3,
            "coupon": "FREE2024",
            "require_tls": false
        }
    ]
}
```

### 2. 爬虫配置 (crawl)

爬虫模块负责从各种数据源自动收集代理订阅。

#### 2.1 全局设置

| 配置项       | 类型    | 必需性 | 默认值 | 说明                       |
| ------------ | ------- | ------ | ------ | -------------------------- |
| `enable`     | boolean | 可选   | `true` | 是否启用爬虫功能           |
| `exclude`    | string  | 可选   | `""`   | 全局排除规则（正则表达式） |
| `max_fails`  | number  | 可选   | `5`    | 失败阈值，超过此值停止尝试 |
| `include_nodes` | boolean | 可选   | `true` | 是否允许单个代理链接       |

#### 持久化配置 (persist)

| 配置项    | 类型   | 必需性 | 默认值             | 说明             |
| --------- | ------ | ------ | ------------------ | ---------------- |
| `subscribe` | string | 可选   | `"crawledsubs"`    | 订阅数据存储键名 |
| `nodes`     | string | 可选   | `"crawledproxies"` | 节点快照存储键名 |

#### 任务参数 (task)

应用于所有爬取源、后续生成 TaskConfig 时使用的参数：

```json
{
    "task": {
        "rename": "🌐 {name}",          // 默认重命名规则
        "include": "",                  // 默认包含规则
        "exclude": "测试|过期"          // 默认排除规则
    }
}
```

#### 2.2 Telegram 爬虫

从 Telegram 公共频道爬取订阅链接。

**全局配置**：

| 配置项    | 类型    | 必需性 | 默认值 | 说明                   |
| --------- | ------- | ------ | ------ | ---------------------- |
| `enable`  | boolean | 可选   | `true` | 是否启用 Telegram 爬虫 |
| `pages`   | number  | 可选   | `5`    | 每个频道爬取的页数     |
| `exclude` | string  | 可选   | `""`   | 频道级别的排除规则     |

**频道配置 (channels)**：

每个频道的具体配置：

```json
{
    "channels": {
        "频道名称": {
            "include": "订阅|vmess|trojan",    // 包含关键词
            "exclude": "付费|广告",            // 排除关键词
            "task": {                          // 频道专用任务参数
                "rename": "📱 TG-{name}"
            },
            "push_to": ["free"]               // 推送到的分组
        }
    }
}
```

**示例配置**：

```json
{
    "telegram": {
        "enable": true,
        "pages": 3,
        "exclude": "spam|ads",
        "channels": {
            "proxy_channel": {
                "include": "订阅|subscription|免费",
                "exclude": "付费|vip|premium",
                "push_to": ["free"]
            },
            "premium_channel": {
                "include": "高级|premium",
                "exclude": "广告",
                "push_to": ["premium"]
            }
        }
    }
}
```

#### 2.3 GitHub 爬虫

从 GitHub 代码和 Issues 中搜索订阅链接。

| 配置项    | 类型    | 必需性 | 默认值 | 说明                 |
| --------- | ------- | ------ | ------ | -------------------- |
| `enable`  | boolean | 可选   | `true` | 是否启用 GitHub 爬虫 |
| `pages`   | number  | 可选   | `2`    | 搜索结果页数         |
| `push_to` | array   | 必需   | `[]`   | 推送到的分组列表     |
| `exclude` | string  | 可选   | `""`   | 排除规则             |
| `exclude_repos`   | array   | 可选   | `[]`   | 排除的仓库名称列表   |

**环境变量**：
```bash
# 方式一：GitHub 会话 Cookie（网页搜索）
GH_COOKIE=user_session_xxxxxxxxxx

# 方式二：GitHub API 令牌（推荐）
GH_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxx
```

**示例配置**：
```json
{
    "github": {
        "enable": true,
        "pages": 3,
        "push_to": ["free"],
        "exclude": "test|demo|example",
        "exclude_repos": ["spam-repo", "fake-proxy"]
    }
}
```

#### 2.4 搜索引擎爬虫

**Google 搜索**：

| 配置项     | 类型    | 必需性 | 默认值  | 说明                 |
| ---------- | ------- | ------ | ------- | -------------------- |
| `enable`   | boolean | 可选   | `false` | 是否启用（默认禁用） |
| `exclude`  | string  | 可选   | `""`    | 排除规则             |
| `limit`    | number  | 可选   | `100`   | 最大搜索结果数       |
| `days`     | number  | 可选   | `7`     | 搜索时间范围（天）   |
| `exclude_sites` | array   | 可选   | `[]`    | 排除的域名列表       |
| `push_to`  | array   | 必需   | `[]`    | 推送到的分组         |

**Yandex 搜索**：

| 配置项     | 类型    | 必需性 | 默认值  | 说明                 |
| ---------- | ------- | ------ | ------- | -------------------- |
| `enable`   | boolean | 可选   | `false` | 是否启用（默认禁用） |
| `exclude`  | string  | 可选   | `""`    | 排除规则             |
| `days`     | number  | 可选   | `3`     | 搜索时间范围（天）   |
| `pages`    | number  | 可选   | `5`     | 搜索页数             |
| `exclude_sites` | array   | 可选   | `[]`    | 排除的域名列表       |
| `push_to`  | array   | 必需   | `[]`    | 推送到的分组         |

**示例配置**：
```json
{
    "google": {
        "enable": false,
        "exclude": "spam|blocked",
        "limit": 50,
        "exclude_sites": ["spam.com", "blocked.site"],
        "push_to": ["free"]
    },
    "yandex": {
        "enable": false,
        "exclude": "spam",
        "days": 7,
        "pages": 3,
        "exclude_sites": ["spam.com"],
        "push_to": ["free"]
    }
}
```

#### 2.5 Twitter 爬虫

从 Twitter 用户时间线爬取代理链接。

**全局配置**：

| 配置项   | 类型    | 必需性 | 默认值 | 说明                  |
| -------- | ------- | ------ | ------ | --------------------- |
| `enable` | boolean | 可选   | `true` | 是否启用 Twitter 爬虫 |

**用户配置 (users)**：

```json
{
    "users": {
        "用户名": {
            "enable": true,              // 是否启用此用户
            "tweets": 30,                // 检查的推文数量
            "include": "proxy|vpn|节点", // 包含关键词
            "exclude": "广告|付费",      // 排除关键词
            "task": {                    // 用户专用任务参数
                "rename": "🐦 Twitter-{name}"
            },
            "push_to": ["free"]         // 推送到的分组
        }
    }
}
```

#### 2.6 仓库爬虫 (repositories)

从指定 GitHub 仓库的提交记录中爬取。

| 配置项      | 类型    | 必需性 | 默认值  | 说明           |
| ----------- | ------- | ------ | ------- | -------------- |
| `enable`    | boolean | 可选   | `false` | 是否启用此仓库 |
| `username`  | string  | 必需   | `""`    | GitHub 用户名  |
| `repo` | string  | 必需   | `""`    | 仓库名称       |
| `commits`   | number  | 可选   | `3`     | 检查的提交数量 |
| `exclude`   | string  | 可选   | `""`    | 排除规则       |
| `push_to`   | array   | 必需   | `[]`    | 推送到的分组   |

**示例配置**：
```json
{
    "repositories": [
        {
            "enable": true,
            "username": "proxy-user",
            "repo": "free-proxy-list",
            "commits": 5,
            "exclude": "test|demo",
            "push_to": ["free"]
        }
    ]
}
```

#### 2.7 自定义页面爬虫 (pages)

从指定网页爬取代理链接。

**基本配置**：

| 配置项    | 类型         | 必需性 | 默认值 | 说明                    |
| --------- | ------------ | ------ | ------ | ----------------------- |
| `enable`  | boolean      | 可选   | `true` | 是否启用此页面          |
| `url`     | string/array | 必需   | `""`   | 目标URL，支持单个或多个 |
| `include` | string       | 可选   | `""`   | 包含规则（正则）        |
| `exclude` | string       | 可选   | `""`   | 排除规则（正则）        |
| `push_to` | array        | 必需   | `[]`   | 推送到的分组            |

**批量页面配置**：

| 配置项        | 类型    | 必需性 | 默认值 | 说明           |
| ------------- | ------- | ------ | ------ | -------------- |
| `paged`    | boolean | 可选   | `true` | 是否为批量页面 |
| `placeholder` | string  | 条件   | `""`   | URL中的占位符  |
| `start`       | number  | 可选   | `1`    | 起始页码       |
| `end`         | number  | 可选   | `10`   | 结束页码       |

**示例配置**：
```json
{
    "pages": [
        {
            "enable": true,
            "url": "https://example.com/proxies",
            "include": "vmess://|trojan://|ss://",
            "exclude": "过期|失效",
            "task": {
                "rename": "🌍 Web-{name}"
            },
            "push_to": ["free"]
        },
        {
            "enable": true,
            "url": "https://example.com/page/{page}",
            "paged": true,
            "placeholder": "{page}",
            "start": 1,
            "end": 5,
            "push_to": ["free"]
        }
    ]
}
```

#### 2.8 脚本爬虫 (scripts) - 插件系统

通过自定义 Python 脚本扩展爬取功能。

| 配置项   | 类型    | 必需性 | 默认值  | 说明                            |
| -------- | ------- | ------ | ------- | ------------------------------- |
| `enable` | boolean | 可选   | `false` | 是否启用此脚本                  |
| `plugin` | string  | 必需   | `""`    | 插件名，对应 `crawl/scripts` 下的注册名 |
| `persist` | string/object | 可选 | | 引用 `storage.items` 名或内联存储项 |
| `task` | object  | 可选   | `{}`    | 生成 TaskConfig 的参数 |

公共字段只有 `enable` / `plugin` / `persist` / `task`，其余为插件私有字段。

**脚本开发示例**：

插件放在 `subscribe/crawl/scripts/` 下，实现 `parse(ctx) -> TConfig` 和 `run(config, ctx) -> ChannelResult`，并用 `plugin` 名注册。

**完整示例**：
```json
{
    "scripts": [
        {
            "enable": true,
            "plugin": "dynamic",
            "persist": "custom_output",
            "task": {
                "enable": true,
                "check_alive": true,
                "exclude": "test|demo",
                "rename": "🔧 API-{name}",
                "push_to": ["premium"]
            }
        }
    ]
}
```

### 3. 分组配置 (groups)

定义输出分组，控制代理的分类和格式转换。

#### 基本配置

| 配置项  | 类型    | 必需性 | 默认值 | 说明                      |
| ------- | ------- | ------ | ------ | ------------------------- |
| `emoji` | boolean | 可选   | `true` | 是否添加国家/地区表情符号 |
| `list_only` | boolean | 可选 | `true` | 转换时只输出代理节点列表 |

#### 输出目标 (targets)

定义此分组要生成的格式及对应的存储配置。键名必须是 [subconverter](https://github.com/asdlokj1qpi233/subconverter) 支持的格式：

**常用格式**：

| 格式键名  | 说明                     | 适用客户端                |
| --------- | ------------------------ | ------------------------- |
| `clash`   | Clash 配置文件           | Clash for Windows, ClashX |
| `mixed`   | 通用节点链接列表 | V2RayN, V2RayNG 等 |
| `singbox` | SingBox 配置文件         | SingBox                   |
| `ss`      | Shadowsocks 格式         | SS 客户端                 |
| `ssr`     | ShadowsocksR 格式        | SSR 客户端                |

**关于 `v2ray` / `v2rayn`**：配置或命令行中仍可填写 `v2ray`、`v2rayn`，程序会自动映射为 `mixed`（生成 `mixed.txt`，`generate.ini` 中写入 `target=mixed`）。建议新配置直接使用 `mixed`。

**完整支持列表**：`clash`、`singbox`、`mixed`、`clashr`、`quan`、`quanx`、`loon`、`ss`、`sssub`、`ssd`、`ssr`、`surfboard`、`surge`。

#### 地理位置规范化 (regularize)

| 配置项        | 类型    | 必需性 | 默认值  | 说明                               |
| ------------- | ------- | ------ | ------- | ---------------------------------- |
| `enable`      | boolean | 可选   | `false` | 是否启用位置规范化                 |
| `locate`      | boolean | 可选   | `true`  | 是否检测节点的落地所在地区/国家    |
| `residential` | boolean | 可选   | `true`  | 是否检测节点类型是否为家庭宽带类型 |
| `bits`        | number  | 可选   | `2`     | 用几位数字填充节点名               |

#### 完整示例

```json
{
    "groups": {
        "premium": {
            "emoji": true,
            "list_only": true,
            "targets": {
                "clash": "premium-clash",
                "mixed": "premium-v2ray",
                "singbox": "premium-singbox"
            },
            "regularize": {
                "enable": true,
                "locate": true,
                "residential": false,
                "digits": 2
            }
        },
        "free": {
            "emoji": true,
            "list_only": false,
            "targets": {
                "clash": "free-clash",
                "mixed": "free-v2ray"
            }
        },
        "backup": {
            "emoji": false,
            "list_only": true,
            "targets": {
                "singbox": "backup-singbox"
            }
        }
    }
}
```

### 4. 存储配置 (storage)

配置输出文件的存储后端，支持多种云存储服务。

#### 全局配置

| 配置项   | 类型   | 必需性 | 默认值  | 说明         |
| -------- | ------ | ------ | ------- | ------------ |
| `engine` | string | 必需   | `"xxx"` | 存储引擎类型 |
| `base`   | string | 可选   | `""`    | API 基础URL  |
| `domain` | string | 可选   | `""`    | 服务域名     |
| `items`  | object | 必需   | `{}`    | 存储项配置   |

#### 支持的存储引擎

| 引擎       | 说明        | 免费额度 | 推荐度 |
| ---------- | ----------- | -------- | ------ |
| `gist`     | GitHub Gist | 无限制   | ⭐⭐⭐⭐⭐  |
| `pastegg`  | Paste.gg    | 有限制   | ⭐⭐⭐⭐   |
| `edgeever` | EdgeEver    | 有限制   | ⭐⭐⭐⭐   |
| `imperial` | ImperialBin | 有限制   | ⭐⭐⭐    |
| `pastefy`  | Pastefy.app | 有限制   | ⭐⭐⭐    |
| `qbin`     | QBin.me     | 有限制   | ⭐⭐     |
| `local`    | 本地存储    | 无限制   | ⭐⭐⭐⭐   |

#### 4.1 GitHub Gist（推荐）

**优点**：免费、稳定、无限制、支持版本控制
**缺点**：需要 GitHub 账号

```json
{
    "storage": {
        "engine": "gist",
        "items": {
            "premium-clash": {
                "username": "your-github-username",
                "gist_id": "your-gist-id",
                "filename": "premium-clash.yaml"
            }
        }
    }
}
```

**必需环境变量**：
```bash
PUSH_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxx  # GitHub 个人访问令牌
```

**获取 Gist ID**：
1. 访问 [GitHub Gist](https://gist.github.com)
2. 创建新的 Gist
3. 从 URL 中获取 ID：`https://gist.github.com/username/【这里是ID】`

#### 4.2 PasteGG 存储

**优点**：支持文件夹组织、API 稳定
**缺点**：需要注册、有使用限制

```json
{
    "storage": {
        "engine": "pastegg",
        "base": "https://api.paste.gg",
        "domain": "https://paste.gg",
        "items": {
            "premium-clash": {
                "username": "your-username",
                "folder_id": "folder-id",
                "file_id": "file-id"
            }
        }
    }
}
```

**必需环境变量**：
```bash
PUSH_TOKEN=your_pastegg_api_key
```

**获取配置信息**：
1. 注册 [Paste.gg](https://paste.gg) 账号
2. 获取 API Key
3. 创建文件夹和文件，记录 ID

#### 4.3 Imperial 存储

**优点**：简单易用、支持密码保护
**缺点**：有文件大小限制

```json
{
    "storage": {
        "engine": "imperial",
        "base": "https://api.imperialb.in",
        "domain": "https://imperialb.in",
        "items": {
            "premium-clash": {
                "file_id": "document-id"
            }
        }
    }
}
```

**必需环境变量**：
```bash
PUSH_TOKEN=your_imperial_api_token
```

#### 4.4 Pastefy 存储

**优点**：现代化界面、API 友好
**缺点**：相对较新的服务

```json
{
    "storage": {
        "engine": "pastefy",
        "base": "https://pastefy.app",
        "items": {
            "premium-clash": {
                "file_id": "paste-id"
            }
        }
    }
}
```

**必需环境变量**：
```bash
PUSH_TOKEN=your_pastefy_api_token
```

#### 4.5 QBin 存储

**优点**：支持密码和过期时间
**缺点**：功能相对简单

```json
{
    "storage": {
        "engine": "qbin",
        "base": "https://qbin.me",
        "items": {
            "premium-clash": {
                "file_id": "file-id",
                "password": "optional-password",
                "expire": 86400
            }
        }
    }
}
```

**配置说明**：
- `password`: 可选，访问密码
- `expire`: 可选，过期时间（秒）

**必需环境变量**：
```bash
PUSH_TOKEN=your_qbin_token
```

#### 4.6 EdgeEver 存储

**优点**：支持 ETag 并发控制、文本附件更新
**缺点**：需要可写的文本附件和 API Token

```json
{
    "storage": {
        "engine": "edgeever",
        "base": "https://note.example.com",
        "items": {
            "premium-clash": {
                "file_id": "resource-id"
            }
        }
    }
}
```

`file_id` 为资源详情接口中可用的附件资源 ID。`base` 为服务地址，可同时设置 `domain` 为公开分享地址；未设置时默认与 `base` 相同。生成的分享原始地址形如：

```text
https://note.example.com/share/asset/resource-id/raw
```

**必需环境变量**：
```bash
PUSH_TOKEN=eev_xxxxxxxxxxxxxxxxxxxx
```

API Token 需要同时具有 `read:resources` 和 `write:resources` 权限。推送时会先读取当前 `resource.sha256`，再通过 `If-Match` 覆盖内容；遇到并发冲突时会重新读取最新版本。

#### 4.7 本地存储

**优点**：完全控制、无限制、高速
**缺点**：需要自行处理文件分发

```json
{
    "storage": {
        "engine": "local",
        "items": {
            "premium-clash": {
                "folder_id": "output/premium",
                "file_id": "clash.yaml"
            }
        }
    }
}
```

**可选环境变量**：
```bash
LOCAL_BASEDIR=/path/to/output/directory  # 基础输出目录
```

**文件路径**：
- 绝对路径：`/path/to/output/directory/output/premium/clash.yaml`
- 相对路径：`./output/premium/clash.yaml`（相对于项目根目录）

#### 存储配置最佳实践

1. **推荐组合**：
   ```json
   {
       "storage": {
           "engine": "gist",
           "items": {
               "premium-clash": {"username": "user", "gist_id": "id1", "filename": "premium.yaml"},
               "free-clash": {"username": "user", "gist_id": "id2", "filename": "free.yaml"},
               "crawledsubs": {"username": "user", "gist_id": "id3", "filename": "subs.json"}
           }
       }
   }
   ```

2. **多后端备份**：
   - 主要使用 GitHub Gist
   - 本地存储作为备份
   - 关键配置使用多个 Gist 分散存储

3. **安全建议**：
   - 定期轮换 API Token
   - 使用专用的 GitHub 账号
   - 避免在公共 Gist 中存储敏感信息



### 核心模块

#### 处理模块 (`process.py`)
主要的协调器，处理完整的工作流程：

**工作流程序列**
```mermaid
sequenceDiagram
    participant User as 用户
    participant Process as 处理模块
    participant Config as 配置
    participant Crawl as 爬虫
    participant Clash as Clash引擎
    participant Convert as 转换器
    participant Push as 推送模块
    
    User->>Process: 运行配置
    Process->>Config: 加载配置
    Config-->>Process: 返回 ProcessConfig
    Process->>Crawl: 执行爬取
    Crawl-->>Process: 返回订阅
    Process->>Clash: 生成配置并测试
    Clash-->>Process: 返回有效代理
    Process->>Convert: 转换格式
    Convert-->>Process: 返回转换后的配置
    Process->>Push: 推送到存储
    Push-->>Process: 确认成功
    Process-->>User: 完成
```

#### 命令行使用
```bash
# 基本使用
python subscribe/process.py -s config.json

# 自定义参数
python subscribe/process.py \
    -s config.json \
    -n 32 \              # 32 线程
    -r 5 \               # 5 次重试
    -t 10000 \           # 10秒超时
    --flexible \         # 灵活邮箱注册
    --invisible          # 隐藏进度条
```

#### 主要参数
- `-s, --server`: 配置文件路径或 URL
- `-n, --num`: 处理线程数（默认：64）
- `-r, --retry`: 失败请求重试次数（默认：3）
- `-t, --timeout`: 超时时间，毫秒（默认：5000）
- `-c, --check`: 仅检查代理活性，不处理
- `-f, --flexible`: 使用 Gmail 别名进行注册
- `-o, --overwrite`: 排除之前运行的剩余代理
- `-i, --invisible`: 隐藏进度指示器

#### 收集模块 (`collect.py`)
用于收集和管理机场订阅的简化工具：

#### 使用流程
```mermaid
flowchart TD
    A[开始收集] --> B{存在订阅?}
    B -->|是| C[加载并验证现有订阅]
    B -->|否| D[重新开始]
    C --> E[检查过期]
    D --> F[爬取机场列表]
    E --> G[与新发现合并]
    F --> G
    G --> H[注册新账号]
    H --> I[验证所有订阅]
    I --> J[测试代理连通性]
    J --> K[转换格式]
    K --> L[上传到存储]
```

#### 命令行使用
```bash
# 基本收集
python subscribe/collect.py -g username/gist-id -k your-token

# 高级选项
python subscribe/collect.py \
    -g username/gist-id \
    -k your-token \
    -t clash mixed singbox \  # 输出格式
    -n 32 \                   # 线程数
    -p 10 \                   # 最大爬取页数
    -f 50 \                   # 最小剩余流量（GB）
    -l 168 \                  # 最小剩余时间（小时）
    --overwrite \             # 覆盖域名列表
    --refresh                 # 仅刷新现有订阅
```

#### 爬虫模块 (`crawl.py`)
处理多源爬取和订阅验证：

#### 爬取源
1. **Telegram 频道**: 爬取公共 Telegram 频道的订阅链接
2. **GitHub**: 在代码和问题中搜索订阅 URL
3. **Google/Yandex**: 搜索引擎爬取订阅模式
4. **Twitter**: 爬取用户时间线的代理链接
5. **自定义页面**: 使用自定义模式直接爬取页面
6. **脚本**: 专门爬取的自定义插件系统

#### 验证过程
```mermaid
flowchart LR
    A[原始 URL] --> B[格式检查]
    B --> C[连通性测试]
    C --> D[内容验证]
    D --> E[订阅信息检查]
    E --> F{有效?}
    F -->|是| G[添加到池中]
    F -->|否| H[标记为失败]
    G --> I[更新成功计数]
    H --> J[更新失败计数]
```

#### 推送模块 (`push.py`)
管理输出到各种存储后端：

#### 存储后端架构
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

### 使用示例

#### 基本工作流程
1. **准备配置**
```bash
cp subscribe/examples/config.default.json my-config.json
# 编辑 my-config.json 设置您的配置
```

2. **运行处理**
```bash
python subscribe/process.py -s my-config.json
```

3. **检查结果**
处理后的配置将上传到您配置的存储后端。

#### 高级场景

**场景 1: 仅爬取模式**
```bash
# 设置环境变量
export WORKFLOW_MODE=1

# 仅运行爬取
python subscribe/process.py -s config.json
```

**场景 2: 自定义机场收集**
```bash
# 从自定义源收集
python subscribe/collect.py \
    -y https://your-airport-list.com \
    -g username/gist-id \
    -k your-token
```

**场景 3: 定时自动化**
```bash
#!/bin/bash
# cron-job.sh

# 设置环境
export WORKFLOW_MODE=0
export SKIP_ALIVE_CHECK=false

# 运行处理
cd /path/to/aggregator
python subscribe/process.py -s my-config.json

# 记录结果
echo "$(date): 处理完成" >> /var/log/aggregator.log
```

**场景 4: 多分组配置**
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

### 最佳实践

#### 性能优化
1. **线程配置**
   - 使用 32-64 线程以获得最佳性能
   - 根据系统资源和网络容量进行调整

2. **爬取效率**
   - 仅启用必要的爬取源
   - 为 Telegram/GitHub 爬取使用适当的页面限制
   - 设置合理的超时和重试限制

3. **存储管理**
   - 为您的规模使用适当的存储后端
   - 考虑本地存储用于高频更新
   - 实施适当的备份策略

#### 安全考虑
1. **凭据管理**
   - 在环境变量中存储敏感令牌
   - 使用具有最小权限的专用服务账户
   - 定期轮换访问令牌

2. **网络安全**
   - 对所有外部通信使用 HTTPS
   - 验证 SSL 证书（设置 `secure: true`）
   - 实施速率限制以避免被阻止

3. **数据隐私**
   - 注意数据保留政策
   - 避免记录敏感信息
   - 尊重 robots.txt 和服务条款

#### 资源管理
1. **内存使用**
   - 在大型爬取操作期间监控内存消耗
   - 对大型数据集使用流处理
   - 实施适当的清理程序

2. **网络资源**
   - 对失败的请求实施指数退避
   - 尽可能使用连接池
   - 监控带宽使用

3. **存储配额**
   - 监控存储后端配额和限制
   - 为旧数据实施轮换策略
   - 在适当的地方使用压缩

## 故障排除

### 常见问题

**配置错误**
```bash
# 错误：无效配置
# 解决方案：验证 JSON 语法
python -m json.tool config.json

# 错误：缺少存储配置
# 解决方案：确保所有引用的存储键都存在于 storage.items 中
```

**网络问题**
```bash
# 错误：连接超时
# 解决方案：增加超时值
python subscribe/process.py -s config.json -t 15000

# 错误：速率限制
# 解决方案：减少线程数并添加延迟
python subscribe/process.py -s config.json -n 16
```

**存储问题**
```bash
# 错误：身份验证失败
# 解决方案：检查令牌有效性和权限
export PUSH_TOKEN=your_valid_token

# 错误：配额超出
# 解决方案：清理旧文件或升级存储计划
```

**二进制下载与转换问题**

- 下载失败或超时：优先用一键脚本预下载并加上镜像或网络代理：
  ```bash
  ./cmd/download-binaries.sh --gh-proxy https://your-mirror.example --retries 5
  # 或使用 HTTP/SOCKS 网络代理
  ./cmd/download-binaries.sh --proxy http://127.0.0.1:7890
  ```
- subconverter Actions 源失败：属正常现象（`nightly.link` 故障或上游 artifact 超过保留期），默认链路会自动回退到 `asdlok-release`；也可手动指定顺序 `--subconverter-sources extended,asdlok-release`。
- 本地残留旧的 LFS 指针小文件：删掉 `clash/` 下的指针文件后执行 `./cmd/download-binaries.sh --force`。
- Windows `.7z` 解压失败（仅兜底源涉及）：执行 `pip install py7zr` 或安装 7-Zip，也可改用 `--subconverter-sources extended` 下载 zip 格式。

### 调试与日志启用详细日志记录：
```bash
# 设置日志级别
export LOG_LEVEL=DEBUG

# 运行详细输出
python subscribe/process.py -s config.json --invisible=false
```

**日志分析**
检查日志中的常见模式：
```bash
# 检查失败的订阅
grep "cannot fetch any proxy" logs/aggregator.log

# 检查存储问题
grep "PushError" logs/aggregator.log

# 检查爬取问题
grep "CrawlError" logs/aggregator.log
```

