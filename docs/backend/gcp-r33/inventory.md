# 对账输入

运行 python3 docs/backend/gcp-r33/check.py before.json after.json。两份文件均为本地 JSON 数组，每个鱼种必须包含全部六槽，按原始 species_id 字符串和规范 role 唯一。每行包含 state（ok、missing、unbound、unknown、broken）。ok 必须包含 version（旧版用稳定指纹）、sha256（实际媒体小写十六进制）、decoded=true。修复行增加 source（exact 或 approved）及 audit（对应持久审计 ID）。授权替换必须可追溯。示例仅为一行结构。

    {"species_id":"demo","role":"HERO","state":"missing","version":"legacy-1"}

退出 2 表示未通过或基线变化须独立复核。清单差异不能通过重做基线消除。脚本不连接云服务，不证明审核、实际内容正确性或手机自动刷新。原始证据、对象名和清单只在 VM 保存。