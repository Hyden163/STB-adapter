#!/bin/bash
# 兼容旧入口：打开网页选择界面
cd "$(dirname "$0")"
exec "$(dirname "$0")/开始替换.command"
