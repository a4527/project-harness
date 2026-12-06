# MCP 추천

MCP는 **추천만** 한다. 설정은 도구마다 다르고(Claude Code: `claude mcp add` 또는 `.mcp.json`, Codex: `~/.codex/config.toml`) 사용자 계정·환경에 묶이므로 하네스가 저장소에 쓰지 않는다. 명령은 바뀔 수 있으니 설치 전에 각 공식 문서를 확인하라고 함께 안내한다.

## 고르는 기준

| MCP | 추천 대상 | 이유 |
| --- | --- | --- |
| Context7 | 라이브러리·프레임워크를 쓰는 모든 코드 프로젝트 | 학습 시점 이후 바뀐 API를 최신 문서로 확인 |
| Playwright | 웹 프론트엔드 | 화면을 실제로 열어 동작 확인 |
| 클라우드 공식 문서(예: AWS Documentation) | 인프라 프로젝트 | 서비스 제약·권한을 공식 문서로 확인 |
| DB | 읽기 전용 계정을 따로 줄 수 있을 때만 | 쓰기 권한 MCP는 추천하지 않는다 |

GitHub MCP는 추천하지 않는다. `gh` CLI로 충분하고 권한 범위를 관리하기 쉽다.

## 설정 예시

Claude Code(사용자 범위):

```bash
claude mcp add --scope user context7 -- npx -y @upstash/context7-mcp
claude mcp add --scope user playwright -- npx -y @playwright/mcp@latest
```

Codex(`~/.codex/config.toml`):

```toml
[mcp_servers.context7]
command = "npx"
args = ["-y", "@upstash/context7-mcp"]

[mcp_servers.playwright]
command = "npx"
args = ["-y", "@playwright/mcp@latest"]
```
