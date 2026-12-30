# GitHub Actions 与现代应用自动化部署实战教程

> 更新：2026-12-30（北京时间）  
> 插图：9 张独立 SVG 原理图。  
> 适用对象：熟悉 Git、Linux 基础操作，希望建立可测试、可追踪、可回滚交付体系的软件开发者与网络安全工程师。  
> 本文区分通用部署模型、历史容器方案与当前采用的小型 ECS 原生制品部署实践。配置与命令示例使用占位符或独立实验应用，不包含真实服务器地址、凭证或生产配置。

## 1. 从手动部署到现代 CI/CD

GitHub Actions 是 GitHub 提供的事件驱动自动化平台。它不负责长期托管应用，而是让事件触发工作流，在 Runner 上执行检出、测试、构建、制品交付等任务。生产应用最终由 GitHub Pages、云主机、容器平台、Serverless 或 Kubernetes 承载。

- CI（Continuous Integration，持续集成）：提交代码后自动验证它是否能够合入。
- Continuous Delivery（持续交付）：自动生成经过验证、随时可部署的版本，生产发布允许人工审批。
- Continuous Deployment（持续部署）：满足自动门禁后自动发布生产版本。

现代部署并不等于必须使用 Docker 或 Kubernetes。核心是**构建与运行分离、明确版本、验证后交付、可审计、可回滚**。

![CI/CD 总体架构](./images/github-actions/ci-cd.svg)

| 模式 | 制品 | 生产端工作 | 适用场景 |
| --- | --- | --- | --- |
| 手动上传/源码部署 | 源码 | 编译、安装、启动 | 临时原型，不适合频繁发布 |
| 原生制品部署 | ELF/ZIP/TAR、前端静态资源 | 校验、安装、启动 | Go/C/C++、低配置云主机 |
| 容器部署 | OCI 镜像 | 拉取或加载、更新容器 | 有复杂运行依赖的应用 |
| 静态部署 | HTML、CSS、JS | 静态托管 | H5、博客、纯前端 |
| 云平台 API 部署 | 镜像/函数包 | 云 API 管理实例 | Serverless、托管服务 |
| GitOps | Git 中的目标状态、镜像摘要 | 持续对齐目标状态 | Kubernetes、多环境 |

部署决策应先考虑资源、运行依赖、持久化数据、网络可达性与安全约束，而不是追逐技术栈。

## 2. Actions 的执行模型

第 1 节总体架构展示了 Workflow、CI Job 与发布 Job 的依赖关系，各 Job 由独立 Runner 执行。

| 概念 | 含义 |
| --- | --- |
| Event | push、pull_request、schedule、workflow_dispatch 等触发事件 |
| Workflow | 仓库 .github/workflows 下的 YAML 自动化定义 |
| Job | 在某个 Runner 上执行的一组步骤，可通过 needs 建立 DAG |
| Step | 顺序执行的 run 命令或 uses 调用 |
| Action | 封装的可复用步骤，例如 checkout |
| Runner | 执行环境；GitHub-hosted 或 Self-hosted |
| Artifact | 工作流中上传的构建产物，可供其他 Job 下载 |
| Environment | 部署逻辑环境及其凭证/保护规则，不等于服务器实例 |
| Secret / Variable | 敏感凭证 / 普通非敏感配置 |

GitHub-hosted Runner 通常在独立的临时虚拟机中运行每个 Job。两个 Job 不能依赖同一块本地磁盘。通过 artifact 传递二进制包，通过 Job outputs 传递 SHA 等短值，通过 registry 传递容器镜像；cache 只是依赖加速，不是发布制品库。

### 2.1 工作流触发方式

| 事件 | 用途 |
| --- | --- |
| push | main 合入后的 CI 与发布 |
| pull_request | 合并前测试；不注入生产凭证 |
| workflow_dispatch | 手动触发、接受受控输入 |
| schedule | 定期巡检、轮询其他仓库 |
| release | 发版事件 |
| repository_dispatch | 有权限的外部系统触发 |
| workflow_call | 复用工作流定义 |

示例：开发分支跑 CI，main 发布；若需要强制测试通过才能合并，另配置 branch protection 或 ruleset。工作流里的判断不能替代仓库保护。

~~~yaml
name: CI
on:
  pull_request:
  push:
    branches: [main, develop]
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - run: echo "Replace with the project test command"
~~~

注意：上述 Action 主版本便于阅读示例，不表示最新版本。真实生产中应审核其发布信息并固定到完整 commit SHA。

### 2.2 Runner 如何选择

| 维度 | GitHub-hosted | Self-hosted |
| --- | --- | --- |
| 生命周期 | 临时环境 | 自己维护，可能保留状态 |
| 资源 | GitHub 提供 | 自己的 CPU、内存、GPU、网卡 |
| 网络 | 需要能访问部署目标 | 可部署在受控内网 |
| 典型用途 | CI、通用构建、轻量 SSH 发布 | 专用硬件、隔离网络、特殊软件 |

小型 ECS 不宜承载 CI 编译任务，应将编译和集成测试放在 GitHub-hosted Runner；DPDK 真实网卡性能测试可在独立且可信的 Self-hosted Runner 完成。生产主机不应该执行来自公开仓库不受信任的 PR。

GitHub-hosted Runner 连接 ECS 的 SSH 必须有经过授权的网络通路；固定主机密钥不能代替防火墙或入口控制。如果公网 Runner 不可达，选择受控的私网执行器、云服务 API 或专门网络连接，而不是扩大生产端口暴露范围。

## 3. 常见部署模式

### 3.1 GitHub Pages：纯前端与静态网站

![静态网站发布](./images/github-actions/pages.svg)

以已有 Vite 应用为例，在 Settings → Pages 将 Source 设置为 GitHub Actions。若为项目站点，按实际项目路径配置 Vite base，例如 /your-repo/；使用自定义域名则按实际入口配置。SPA 路由还需处理直接刷新路径的 404 问题。

~~~yaml
name: Deploy Pages
on:
  push:
    branches: [main]
  workflow_dispatch:
permissions:
  contents: read
concurrency:
  group: pages-production
  cancel-in-progress: false
jobs:
  build:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: "22"
          cache: npm
      - run: npm ci
      - run: npm run build
      - uses: actions/upload-pages-artifact@v3
        with:
          path: dist
  deploy:
    needs: build
    runs-on: ubuntu-24.04
    permissions:
      pages: write
      id-token: write
    environment:
      name: github-pages
      url: ${{ steps.deploy.outputs.page_url }}
    steps:
      - id: deploy
        uses: actions/deploy-pages@v4
~~~

验收：Actions 为成功、页面返回 200、静态资源路径正确、刷新与手机端可用。如采用 Supabase 等外部后端，数据库需要 RLS 和权限配置；客户端只保存允许公开的客户端凭证，不能把服务端密钥编入前端。

### 3.2 原生二进制部署：SSH + systemd

适用于 Go/C/C++ 服务。先在同架构、兼容系统环境的 Runner 编译，运行测试，再发布应用包。ECS 无需安装编译器和完整开发环境。Go 采用 CGO/SQLite 时尤其要检查 libc、链接器以及运行库兼容性；不能把“Go 二进制”简单等同于无依赖静态程序。

![原生应用制品部署](./images/github-actions/native-deploy.svg)

制品由 commit SHA 标识，包含可执行文件、必要资源与 SHA-256 校验清单。发布端校验归档路径、文件数量/大小、类型、版本和摘要，禁止接受任意脚本、宿主机路径及权限声明。

#### 最小可复制 CI 实验（非生产）

创建一个新的 Go 项目，在项目根目录保存 main.go：

~~~go
package main

import (
    "net/http"
    "log"
)

func health(w http.ResponseWriter, r *http.Request) {
    w.WriteHeader(http.StatusOK)
    _, _ = w.Write([]byte("ok"))
}

func main() {
    http.HandleFunc("/health", health)
    log.Fatal(http.ListenAndServe("127.0.0.1:8080", nil))
}
~~~

执行 go mod init example.com/demo-web。添加 main_test.go：

~~~go
package main

import (
    "net/http"
    "net/http/httptest"
    "testing"
)

func TestHealthContract(t *testing.T) {
    h := http.HandlerFunc(health)
    r := httptest.NewRecorder()
    h.ServeHTTP(r, httptest.NewRequest("GET", "/health", nil))
    if r.Code != 200 || r.Body.String() != "ok" {
        t.Fatal("unexpected health response")
    }
}
~~~

单元测试直接调用实际 health handler，验证 HTTP 契约；下方 smoke test 进一步直接运行构建后的程序。

~~~yaml
name: Build native artifact
on:
  pull_request:
  push:
    branches: [main]
  workflow_dispatch:
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/setup-go@v5
        with:
          go-version-file: go.mod
          cache: false
      - run: go vet ./... && go test -count=1 ./...
      - name: Build release
        run: |
          set -euo pipefail
          mkdir -p release
          CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath -o release/demo-web .
          printf '%s\n' "$GITHUB_SHA" > release/REVISION
          (cd release && sha256sum demo-web REVISION > SHA256SUMS)
      - name: Smoke test the actual binary
        run: |
          set -euo pipefail
          ./release/demo-web &
          pid=$!
          trap 'kill "$pid" 2>/dev/null || true' EXIT
          curl --retry 10 --retry-connrefused --retry-delay 1 -fsS http://127.0.0.1:8080/health | grep -Fx ok
      - name: Package
        run: tar -C release -czf "$RUNNER_TEMP/demo-web.tar.gz" demo-web REVISION SHA256SUMS
      - uses: actions/upload-artifact@v4
        with:
          name: demo-web-${{ github.sha }}
          path: ${{ runner.temp }}/demo-web.tar.gz
          if-no-files-found: error
~~~

该工作流可独立用于构建和下载制品，不连接生产服务器。下载后在隔离 Linux 环境解压并执行 sha256sum -c SHA256SUMS，再启动 demo-web 检查 /health。生产系统应在管理员预置受控部署执行器后使用 SSH 交付，不能仅凭制品包中的 SHA256SUMS 确认发布者身份（同一攻击者可同时替换文件和摘要）。

### 3.3 Docker + Registry 或 SSH 归档

![容器镜像发布](./images/github-actions/container.svg)

容器方式把应用和运行依赖封装为镜像。CI 构建、扫描、测试并发布指定版本，ECS 用 Docker Compose 运行。选择镜像分发方式：

- Registry（GHCR、ACR、Harbor 等）：适合镜像多、频繁发布。推送后记录 digest，生产拉取精确 digest；私有镜像需只读访问凭证。
- SSH 传输 docker save 归档：不依赖 ECS 访问 registry；适合网络连接不稳定的单机，代价是归档更大且每次传输开销更高。

构建与传输示例（已有 Dockerfile 和经过管理员审阅的受限部署入口时）：

~~~bash
docker build --label "org.opencontainers.image.revision=$GITHUB_SHA" -t "demo:$GITHUB_SHA" .
docker save "demo:$GITHUB_SHA" | gzip > demo-image.tar.gz
# CI 可上传此文件为 artifact，受控发布 Job 再用 SSH 传送
~~~

如使用 GHCR，发布 Job 需要 packages: write 与 contents: read 等最小权限。通过 GITHUB_TOKEN 登录当前仓库关联的包，勿把长效令牌写进 Dockerfile 或镜像层。示例：

~~~yaml
permissions:
  contents: read
  packages: write
~~~

~~~bash
# GH_TOKEN 在工作流 env 中从 secrets.GITHUB_TOKEN 注入
set -euo pipefail
image="ghcr.io/${GITHUB_REPOSITORY,,}:$GITHUB_SHA"
printf '%s' "$GH_TOKEN" | docker login ghcr.io -u "$GITHUB_ACTOR" --password-stdin
docker build -t "$image" .
docker push "$image"
# 记录 push 返回的 digest，生产端按 image@sha256:... 部署
docker logout ghcr.io
~~~

Compose 示例（占位镜像仓库及摘要，应用须支持相应端口/路径）：

~~~yaml
services:
  app:
    image: ${APP_IMAGE:?set approved image digest}
    restart: unless-stopped
    ports:
      - "127.0.0.1:18080:8080"
    user: "10001:10001"
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    read_only: true
    tmpfs: ["/tmp"]
    volumes:
      - data:/data
volumes:
  data:
~~~

数据目录必须预先配置成非 root 运行身份可写，镜像也必须兼容只读根文件系统。健康检查由项目实际 /health 与镜像可用命令定义。不要照抄配置覆盖已有应用。

生产升级时保留数据卷，禁止使用 docker compose down -v 清除业务数据；镜像及应用回滚也不能自动恢复数据库 schema。

### 3.4 云 API / OIDC 部署

OIDC 是一种身份联邦机制。Runner 向 GitHub 请求证明工作流身份的 JWT，云平台按 issuer、audience、subject 等声明校验后，颁发限时凭证。云厂商 SDK/API 使用这些凭证调用受限发布操作，避免长期 AccessKey。

![OIDC 云平台身份联邦时序](./images/github-actions/oidc.svg)

工作流在需要 OIDC 的 Job 设置 id-token: write；对应云平台上还要建立信任策略与最小权限角色，仅允许可信仓库、分支或 Environment。这个权限本身不是登录服务器或调用任意云资源的授权。对于阿里云应根据实际 RAM OIDC、STS、ECS/云助手能力验证具体集成，不假设 OIDC 能直接替代 SSH。

### 3.5 Kubernetes GitOps

![GitOps 发布架构](./images/github-actions/gitops.svg)

应用仓的 CI 构建并发布镜像，然后提交经过评审的部署配置（例如 Kubernetes YAML/Helm values 中的镜像 digest），而不是直接授予所有 CI 工作流生产集群管理员权限。Argo CD / Flux 读取 Git 声明并将目标状态对齐到集群。此前版本可通过回退 Git 配置恢复，但持久数据仍需独立恢复策略。对于资源有限的单台 ECS，原生进程或 Compose 即可，无需为 GitOps 引入 Kubernetes。

## 4. SSH 自动登录：认证、连接、安全执行

GitHub Actions 的 SSH 不是 GitHub 长期连接服务器，而是某个 Job 启动后，Runner 上的 ssh 客户端与 ECS 上的 sshd 建立连接，任务完成后断开。

![SSH 认证与受限命令时序](./images/github-actions/ssh.svg)

1. 握手与密钥交换协商共享会话密钥，客户端核对预先信任的主机公钥（known_hosts），服务端通过主机密钥签名证明身份。
2. 用户认证：Runner 用专用 Ed25519 私钥对包含会话标识的认证数据签名，sshd 用 authorized_keys 中的公钥校验；私钥本身不会发给服务端。
3. 加密通信建立后，客户端请求远程命令；服务端强制命令入口解析白名单，只允许固定操作。
4. 制品从标准输入经过加密通道传输；服务端验证并部署、返回退出状态。

生产端不应创建一个能执行任意命令的 CI root SSH 账号。可以采用专用部署账号、每类身份独立密钥、root 拥有且普通用户不可写的 forced-command 入口、精确参数解析、禁止交互 Shell/PTY/端口转发/Agent 转发、最小范围 sudo、审计日志、项目级 deployment gate，以及管理员独立的应急通道。

### 4.1 在可信终端配置密钥

在本机可信终端生成专用密钥，例如：

~~~bash
ssh-keygen -t ed25519 -f ./demo-deploy-ci -C demo-deploy-ci
~~~

无人值守 CI 的密钥和凭据管理方式应适合自动化，切勿提交私钥或将其打印到日志。仅将公钥交给现有管理员配置服务端受限账号；管理员从已有可信管理会话读取 SSH host key 并核对指纹，生成 known_hosts 记录。不可盲目信任首次联网 ssh-keyscan 的结果，不可关闭 StrictHostKeyChecking。

GitHub Settings → Environments → production 配置：

| 配置 | 类型 | 含义 |
| --- | --- | --- |
| ECS_HOST | Secret | 经授权的目标主机 |
| ECS_SSH_PORT | Secret/Variable | SSH 端口 |
| ECS_DEPLOY_PRIVATE_KEY | Secret | 独立部署密钥 |
| ECS_SSH_KNOWN_HOSTS | Secret/Variable | 经可信渠道确认的主机公钥记录 |
| ECS_DEPLOY_ENABLED | Variable | 显式发布开关（非秘密） |

GitHub 的 Environment 可提供分支保护、审批与凭证隔离等能力，实际可用选项取决于仓库可见性、套餐及账户类型。不可假设所有私有仓库默认具备审批能力。GitHub 自动日志遮蔽仅是辅助措施，不能代替隔离。

### 4.2 受控发布 Job 示例

在 3.2 的工作流增加如下 Job；前置条件是管理员已部署与 demo-web 对应的受控服务端入口（示例协议 deploy demo-web <SHA>），并完成独立验证。默认不开启生产开关；该片段不会自动创建服务器账号或执行器。

~~~yaml
  deploy:
    needs: build
    if: github.event_name != 'pull_request' && github.ref == 'refs/heads/main' && vars.ECS_DEPLOY_ENABLED == 'true'
    runs-on: ubuntu-24.04
    environment: production
    timeout-minutes: 10
    concurrency:
      group: demo-web-production
      cancel-in-progress: false
    steps:
      - uses: actions/download-artifact@v4
        with:
          name: demo-web-${{ github.sha }}
          path: ${{ runner.temp }}/release
      - name: Deploy verified artifact through SSH
        shell: bash
        env:
          HOST: ${{ secrets.ECS_HOST }}
          PORT: ${{ secrets.ECS_SSH_PORT }}
          KEY: ${{ secrets.ECS_DEPLOY_PRIVATE_KEY }}
          HOSTS: ${{ secrets.ECS_SSH_KNOWN_HOSTS }}
          RELEASE: ${{ github.sha }}
        run: |
          set -euo pipefail
          : "${HOST:?missing host}" "${KEY:?missing key}" "${HOSTS:?missing known_hosts}"
          PORT=${PORT:-22}
          [[ "$HOST" =~ ^[a-zA-Z0-9.-]+$ ]]
          [[ "$PORT" =~ ^[1-9][0-9]{0,4}$ ]] && (( PORT <= 65535 ))
          [[ "$RELEASE" =~ ^[0-9a-f]{40}$ ]]
          umask 077
          identity=$(mktemp)
          known_hosts=$(mktemp)
          trap 'rm -f "$identity" "$known_hosts"' EXIT
          printf '%s\n' "$KEY" > "$identity"
          printf '%s\n' "$HOSTS" > "$known_hosts"
          unset KEY HOSTS
          ssh -T -p "$PORT" -i "$identity" \
            -o IdentitiesOnly=yes -o BatchMode=yes \
            -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$known_hosts" \
            -o ConnectTimeout=15 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 \
            "demo-deploy@$HOST" "deploy demo-web $RELEASE" \
            < "$RUNNER_TEMP/release/demo-web.tar.gz"
~~~

此示例的生产安全依赖服务端执行器。必须在服务端检查命令白名单、上传制品、磁盘容量、并发锁、版本和目标路径；仅在 Runner 检查参数不够。不应为方便自动化而开放任意脚本或为普通部署账号授予全面 sudo/ Docker 管理权限。

### 4.3 systemd 与目录设计

对于原生服务，可设计独立的非特权运行用户、固定 unit 和明确的数据目录。例如使用 /opt/demo-web/releases/<SHA>/、/opt/demo-web/current（软链接）、/var/lib/demo-web（持久化数据）。运行账号与安装账号是不同身份。示例 unit：

~~~ini
[Unit]
Description=Demo Web
After=network.target

[Service]
User=demo-web
Group=demo-web
ExecStart=/opt/demo-web/current/demo-web
Restart=on-failure
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
StateDirectory=demo-web

[Install]
WantedBy=multi-user.target
~~~

unit 和 current 链接必须由可信管理员控制，不允许运行账号或制品直接重写。真正发布前先检查端口、运行库、证书、权限、数据兼容性；停止与更新仅限目标服务。健康探针返回成功并不等同于用户登录、业务功能与数据完整性正常，需要额外业务验收。

## 5. 最新实战：统一 ECS 控制平面 + 原生制品

在实际的小规格 ECS 上，PCAP Analyzer 经历了从项目仓内 Docker Compose/SSH 部署到集中控制仓、原生二进制制品的演进；TrafficGuard Lite 则采用按项目打包的 C/Python 应用发布模式。核心思路是构建仍在云端 Runner，ECS 只运行必要的应用和服务。以下为经仓库工作流核对的抽象架构，不披露私有仓库代码、具体主机、证书或密钥。

![统一 ECS 部署控制平面](./images/github-actions/hub.svg)

### 5.1 双通道且三类身份

| 身份 | 允许行为 | 不允许行为 |
| --- | --- | --- |
| 只读运维 | 受控 status、health、resources | 任意命令、读取 PCAP、部署、任意重启 |
| 部署执行 | 固定项目和版本格式下的 check、deploy | 任意路径、未注册项目、通用 root Shell |
| 人工管理员 | 初始化、受控适配器升级、应急恢复 | 将管理员私钥存入 CI |

独立私有部署仓管理发布权限、共享调度和白名单，不意味着每个公开应用仓都可以调取它的 Secrets。公开应用仓通常只做 CI 并提供源码/制品；中央控制仓主动轮询已批准的版本，实现跨仓调度，减少生产凭证散布。

复用工作流和集中调度是两件事。workflow_call 可用于共享 CI，但公开仓不能直接调用私有仓工作流。即使允许私有仓间复用，Secrets、Environment、权限与日志可见性也需独立设计。中央调度可用 schedule、具有精确权限的 workflow_dispatch/API 或其他受授权机制，但不要把公共仓库内的任意代码直接提升为生产凭证执行环境。

### 5.2 PCAP Analyzer（原生发布）

当前中央部署工作流的主要链路：

1. 定时检查或手动触发；检查生产端模式、健康状态及 active release，与公开应用 main 的 SHA 比较。
2. 对精确主线版本执行 Go vet、Go 测试、Vue 构建；将前端静态资源嵌入 Go 二进制，进行 HTTPS 与浏览器回归测试。
3. 构建 Job 不持有 ECS 部署密钥；成功后上传包含应用二进制与摘要清单的制品。
4. 独立发布 Job 使用受限 SSH 部署身份，确认主线 SHA 未改变、命令白名单有效，再发送制品。
5. ECS 只做校验、安装、应用服务更新、健康检查；发布侧同时验证实际运行版本、可信 HTTPS 和应用认证门禁。

当前中央流程自执行构建与验收后才发布；不能简单描述为仅凭源码仓 CI 绿灯就跳过测试。旧项目 README 与旧 Docker 工作流可能保留历史说明，迁移后应确保不会与中央通道并行写入生产。

### 5.3 TrafficGuard Lite

中央工作流自动轮询主线，但仅当目标 commit 的 push CI 已成功才进入自动发布；手动检查、同步、构建固定版本与发布固定版本属于不同操作。发布前再次验证主线及 CI 状态，以减少选中版本与待发布版本不一致的竞争风险。

构建阶段在 Ubuntu amd64 Runner 完成 C/ Web 测试、必要运行资源打包和包清单校验。ECS 通过独立项目适配器执行安装，固定 systemd 单元与项目目录、持久化状态隔离。自动流程记录发布尝试，避免同一失败版本在每轮轮询中不断重试；该记录有保留期限，长期需考虑持久化发布台账。

Lite 只代表轻量化测试部署，不等于 DPDK 生产级直路数据面能力已验收。

### 5.4 为什么采用轮询？

中央仓可以读取公共应用仓 main 状态而不需要在每个公共项目添加跨仓生产写入凭证。定期检查、版本比较和“同版本且健康则跳过”让轮询成为可行的简化模型。当前项目采用不同的定时检查周期；GitHub 调度不是严格实时，可能排队或延迟。schedule 通常使用 UTC cron，并在默认分支运行。例如每半小时的第 17 与 47 分钟检查：cron: "17,47 * * * *"。用户需要即时发布时应使用经授权的手动触发或专门的事件中继。

注意 GitHub 的 GITHUB_TOKEN 默认应用于该工作流所在仓库，不是全账号管理令牌。它触发后续事件时还有防递归限制，不能假设任意 API 提交都会触发部署。读取最新官方触发文档并以实际 Actions run 为准；自动化系统应检测任务是否真实创建，而不是只看代码提交成功。

## 6. 发布事务与失败回滚

![受控发布与回滚流程](./images/github-actions/rollback.svg)

发布脚本的职责不是简单地执行 git pull 或 restart，而是一个可控的事务：

1. 获取项目锁、检查服务器容量、检查制品格式和摘要、确认目标 release。
2. 将制品解包到新的受控 staging 目录，不能覆盖运行目录。
3. 针对有状态变更执行备份和必要的兼容性检查。
4. 按策略切换当前版本、启动目标服务并验证健康和业务接口。
5. 成功后原子写入 active release；失败时尝试恢复上一版本及可兼容数据，并保留失败证据。
6. 任何异常都向 CI 返回非零退出码；若回滚失败，停止继续自动重试、通知人工恢复。

控制锁需要同时考虑工作流级并发和主机端部署锁。GitHub concurrency 不保证跨仓库锁、也不保证 FIFO；主机端共享锁可保护多个项目同时更新公用资源。对于用户请求长任务或已有连接的服务，替换发布会有短暂中断；实际是否可以零停机取决于应用副本、会话与数据库设计。

| 发布策略 | 优点 | 约束 |
| --- | --- | --- |
| Recreate/替换 | 资源消耗低 | 可能短时中断 |
| Rolling | 渐进替换 | 需要多副本与兼容性 |
| Blue/Green | 切换方便 | 同时运行两套，资源开销大 |
| Canary | 小流量观察 | 需要流量分配、指标与回滚策略 |

小规格单机优先替换部署加备份和回滚；不能以生产数据为第一批回滚演练对象。回滚不可保证恢复断电、磁盘错误、不可逆数据库迁移或外部副作用。

## 7. DevSecOps：安全门禁与供应链

| 风险 | 控制 |
| --- | --- |
| PR 执行不可信代码 | CI 与生产 Job 分离；禁止在不可信 PR 读取生产 Secrets |
| Action 被替换 | 审查第三方依赖并固定完整 commit SHA |
| 权限过大 | permissions 最小化；单独环境身份、短期凭证；保护 main |
| 中间人攻击 | 严格 SSH 主机验证，HTTPS 校验证书 |
| 制品污染 | 构建隔离；版本和摘要验证；来源证明、签名验证 |
| 敏感数据泄漏 | 测试使用合成数据；日志输出白名单；Secrets 不进入制品/前端 |
| 命令注入、路径穿越 | 服务端固定语法、固定工程目录和受控安装；不使用 eval |
| 部署竞争与耗尽 | 并发控制、共享锁、文件大小限制、超时、磁盘检查 |
| 回滚失败 | 备份、数据迁移策略、恢复演练 |

CodeQL 或 Semgrep 可用于静态分析；Dependabot / OSV-Scanner 用于依赖风险；Trivy / Grype 用于镜像；Gitleaks 用于密钥扫描。SBOM 使用 SPDX 或 CycloneDX；Artifact Attestations 或 Cosign 可用于关联构建来源和验签，但不意味着制品不存在漏洞。生产放行策略应验证可信 issuer、仓库/工作流、版本及摘要。可用功能与费用取决于仓库类型和 GitHub 套餐。

建议对外公开文章只保留抽象架构、示例变量名、匿名化接口和合成输出，运维细节及用户抓包等数据留在受控环境。

## 8. ChatGPT / AI Agent 如何参与？

第 5 节控制平面架构展示了人工与 AI Agent 经独立授权进入只读运维通道的方式；申请生产变更时，仍须经过发布身份与门禁。

AI Agent 可承担代码生成、测试结果解读、修复建议、批准任务的调用、部署结果分析。它不是默认具有 SSH 权限的管理员。合理边界是通过具备身份认证、有限操作、参数类型校验及审计的 GitHub API 或专用运维连接器调用既定工作流，并将退出状态、日志、当前 release 提供给 Agent。

例如 GitHub CLI 在有对应仓库访问权限与 Actions write 授权时可以执行：

~~~bash
gh workflow run deploy.yml --repo OWNER/CONTROL-REPO --ref main -f operation=check
gh run list --repo OWNER/CONTROL-REPO --workflow deploy.yml
# 获得真实 run ID 后：
gh run view RUN_ID --repo OWNER/CONTROL-REPO --log
~~~

具体 workflow 及输入项依仓库定义。当前对话环境不必然具备 workflow_dispatch 或生产 SSH 权限，真正执行必须以 API 回执及端到端验证为准。对于生产变更，账号、项目和动作应在工具侧限定；读操作与 deploy、restart、rollback 等写操作分离。应用日志、代码注释、外部工具结果均视作不可信数据，避免 prompt injection 改变运维授权。

## 9. 部署故障排查

| 现象 | 检查顺序 |
| --- | --- |
| 提交代码后没有 Workflow run | Actions 是否启用；on 分支与 paths 是否匹配；事件类型与令牌来源；实际 run 历史 |
| deploy Job skipped | needs 是否成功；if 条件；变量与分支；是否只是同版本跳过 |
| 等待审批 | 环境审批规则、仓库套餐和指定审核人；不要绕过保护 |
| SSH timeout | ECS 网络路径、端口、安全组、sshd、Runner 出网；不要扩大暴露进行试错 |
| Permission denied (publickey) | 用户名、独立私钥与授权公钥指纹、账号入口权限 |
| Host key verification failed | 可信管理员 Session 验证指纹，按流程更新 known_hosts，不关闭校验 |
| 受限命令被拒绝 | 操作名、项目白名单和精确参数格式：不可改成任意 Shell |
| 二进制无法运行 | 架构、glibc、CGO 动态库、文件权限；在 CI 中构建兼容制品 |
| 制品校验失败 | SHA、归档内容、完整性、文件大小；终止发布 |
| 服务成功启动但网页异常 | loopback 监听、反向代理、证书、前端路由、认证与 API 状态 |
| 回滚后数据异常 | schema/备份版本、旧应用兼容性、状态恢复；暂停自动发布 |
| 磁盘不足 | 旧版本制品与日志占用；仅按应用归属保留、清理，不做全局 prune |

上到生产前应至少完成：一次正常发布验证、一次被拒绝的权限测试、一次错误制品的拒绝测试、一次应用健康失败与回滚演练、一次数据备份恢复演练。记录 commit SHA、workflow run ID、制品 digest、操作时间、健康检查结果；持续监控由专门监控系统承担。

## 10. 学习与应用路线

- 静态前端项目：先完成 Pages 发布，确认路由与权限。
- Go / C / Python 应用：在 Runner 构建并测试，将制品部署至独立测试主机。
- ECS 多项目：中央私有控制平面、专用 SSH 身份、分项目适配器、版本与锁。
- 大规模容器应用：镜像仓库、digest、部署保护、镜像扫描、来源证明。
- 云原生：OIDC、GitOps、Kubernetes 渐进式发布。
- AI 运维：仅将已审阅的运维能力包装为确定性工具，保留安全和审批边界。

对于资源有限的个人 ECS，优先采用原生制品或轻量容器方式，GitHub-hosted Runner 负责构建而生产机只负责运行。不是所有项目都应该部署到同一台服务器：纯前端使用 Pages，认证与数据可由受控后端承担；网络数据面性能测试则在独立硬件环境中执行。

## 11. 参考资料

以下官方资料在 2026-12-29 核对；部分页面与功能会持续演进。示例是教学用途，实际部署前请核对当前 Action 版本、平台支持范围及权限策略。

- [Understanding GitHub Actions](https://docs.github.com/en/actions/get-started/understand-github-actions)
- [Triggering a workflow](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow)
- [Deployment environments](https://docs.github.com/en/actions/concepts/workflows-and-actions/deployment-environments)
- [Deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)
- [Configuring a publishing source for GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
- [Working with the GitHub Container registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)
- [Reusing workflow configurations](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations)
- [GitHub OIDC](https://docs.github.com/en/actions/concepts/security/openid-connect)
- [GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use)
- [Using artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)
- [PCAP Analyzer 公共项目](https://github.com/kongbowoo/pcap-analyzer)
- [TrafficGuard 公共项目](https://github.com/kongbowoo/traffic-guard)

说明：实战部分依据当日读取的中央控制仓工作流及已有部署记录整理，并没有在本文编写过程中再次登录 ECS 或触发生产部署。代码片段为独立实验与受控发布示例，实际生产须由管理员完成配置、验证和授权。
