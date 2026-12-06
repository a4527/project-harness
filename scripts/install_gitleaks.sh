#!/bin/sh
# project-harness: 버전과 SHA-256을 고정한 Gitleaks를 저장소의 .tools/에 설치한다(sudo 불필요).
# hook과 CI(.github/workflows/secret-scan.yml)가 같은 버전을 쓴다. 버전을 올리면 둘 다 바꾼다.
set -eu

VERSION="8.30.1"

case "$(uname -s)-$(uname -m)" in
    Linux-x86_64)   platform=linux_x64;    sha=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb ;;
    Linux-aarch64|Linux-arm64)
                    platform=linux_arm64;  sha=e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080 ;;
    Darwin-x86_64)  platform=darwin_x64;   sha=dfe101a4db2255fc85120ac7f3d25e4342c3c20cf749f2c20a18081af1952709 ;;
    Darwin-arm64)   platform=darwin_arm64; sha=b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5 ;;
    *)
        echo "지원하지 않는 플랫폼: $(uname -s)-$(uname -m). https://github.com/gitleaks/gitleaks#installing 참고" >&2
        exit 1
        ;;
esac

repo_root=$(git rev-parse --show-toplevel)
dest="$repo_root/.tools"
if [ -x "$dest/gitleaks" ] && "$dest/gitleaks" version 2>/dev/null | grep -q "$VERSION"; then
    echo "Gitleaks $VERSION 이미 설치됨: $dest/gitleaks"
    exit 0
fi

archive="gitleaks_${VERSION}_${platform}.tar.gz"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

curl --fail --silent --show-error --location \
    "https://github.com/gitleaks/gitleaks/releases/download/v${VERSION}/${archive}" \
    --output "$tmp/$archive"

if command -v sha256sum >/dev/null 2>&1; then
    actual=$(sha256sum "$tmp/$archive" | cut -d' ' -f1)
else
    actual=$(shasum -a 256 "$tmp/$archive" | cut -d' ' -f1)
fi
if [ "$actual" != "$sha" ]; then
    echo "체크섬 불일치: $archive (expected $sha, got $actual)" >&2
    exit 1
fi

mkdir -p "$dest"
tar -xzf "$tmp/$archive" -C "$tmp" gitleaks
mv "$tmp/gitleaks" "$dest/gitleaks"
chmod +x "$dest/gitleaks"

if ! grep -qxF ".tools/" "$repo_root/.gitignore" 2>/dev/null; then
    printf '\n# project-harness 로컬 도구\n.tools/\n' >> "$repo_root/.gitignore"
fi
"$dest/gitleaks" version
