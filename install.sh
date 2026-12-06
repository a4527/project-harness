#!/bin/sh
# project-harness 스킬을 Claude Code(~/.claude/skills)와 Codex(~/.agents/skills)에 symlink로 설치한다.
# 저장소를 git pull하면 두 도구 모두 바로 새 버전을 쓴다.
# 사용법: ./install.sh [--uninstall]
set -eu

src=$(cd "$(dirname "$0")" && pwd)/skills/project-harness
targets="$HOME/.claude/skills $HOME/.agents/skills"

for dir in $targets; do
    link="$dir/project-harness"
    if [ "${1:-}" = "--uninstall" ]; then
        if [ -L "$link" ]; then
            rm "$link"
            echo "제거: $link"
        fi
        continue
    fi
    mkdir -p "$dir"
    if [ -L "$link" ]; then
        if [ "$(readlink "$link")" = "$src" ]; then
            echo "이미 설치됨: $link"
            continue
        fi
        rm "$link"
    elif [ -e "$link" ]; then
        echo "건너뜀: $link 가 이미 있다(symlink 아님). 확인 후 직접 지운다." >&2
        continue
    fi
    ln -s "$src" "$link"
    echo "설치: $link → $src"
done
