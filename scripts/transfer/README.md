# 纯文本项目传输（TSC2PACK）

把当前项目相对基准项目（`/Users/lanhu/Projects/TSConstructor`）的改动，打包成 **3–5 个 `.txt` 文件**，通过任意只能传文本的渠道发送，在目标机上一键更新到完全一致的状态。

- 不依赖 git 提交/push，也不需要目标机有 git 仓库；
- **相同文件跳过**，不同/新增文件**整文件传输**（不生成相对补丁）；
- 删除项单独记录；
- 二进制文件自动 base64；
- `.gitignore` 命中的路径默认排除（用只读 `git check-ignore --no-index` 判定；无 git 时回退到内置简化匹配）；
- 内置排除：`.git`、`node_modules`、`dist`、`artifacts`、`.claude` 等。

## 1. 打包（源机器）

```bash
node scripts/transfer/pack.mjs \
  --base /Users/lanhu/Projects/TSConstructor \
  --current /Users/lanhu/Projects/TSConstructor-main \
  --out ~/tsc2-transfer
```

输出：

```text
~/tsc2-transfer/
├─ part-1-of-2.txt
├─ part-2-of-2.txt
└─ apply.mjs.txt
```

本次实测：52 个变更/新增文件、0 删除、73 个相同文件跳过；payload 516 KiB base64，2 个分片，每个约 267 KiB。

### 可选参数

| 参数 | 作用 |
| --- | --- |
| `--include artifacts` | 连同被 `.gitignore` 排除的 `artifacts/` 一起传（案例证据；增加约 440 KiB 原始内容） |
| `--max-chars 150000` | 缩小单片体积；当前内容会变成 4 个分片 + apply = 5 个文件 |
| `--parts 3` | 强制分片数（上限 5） |
| `--case my-case` | 自定义 case id，写入每个分片头 |

> 打包目录建议放在项目外（如 `~/tsc2-transfer`）。若放在项目内，packer 会自动排除该输出目录。

## 2. 接收（目标机器）

目标机上应已有基准项目（可以直接是 `/Users/lanhu/Projects/TSConstructor`）。

```bash
# 收到的文件放在同一目录，例如 ~/Downloads/tsc2-transfer
cd ~/Downloads/tsc2-transfer
cp apply.mjs.txt apply.mjs

# 先预演：只校验并列出将写入的文件
node apply.mjs --target /Users/lanhu/Projects/TSConstructor --dir . --dry-run

# 正式应用（建议加 --backup）
node apply.mjs --target /Users/lanhu/Projects/TSConstructor --dir . --backup
```

`--backup` 会把被覆盖/删除的旧文件复制到目标目录下的 `.tsc2pack-backup/<时间戳>/`。

### 严格镜像（可选）

```bash
node apply.mjs --target <dir> --dir . --backup --prune
```

`--prune` 会删除目标目录中“当前项目不存在”的文件（跳过 `.git`、`node_modules`、`artifacts`、`.claude` 等内置排除目录，以及归档中声明的跳过项）。默认不 prune，避免误删目标机本地文件。

## 3. 校验机制

每个分片包含：

```text
TSC2PACK/1
PART i/N
CASE <id>
FULL_SHA256 <全部分片拼接后的 base64 哈希>
PART_SHA256 <本分片内容哈希>
---PAYLOAD---
...
---END---
```

应用时依次验证：分片数量与序号、case 一致、分片哈希、整体哈希、归档内每个文件的长度与 SHA-256、写入后的最终状态与完整清单一致。

## 4. 本次端到端验证结果

- 从基准项目副本应用后：**125/125 文件哈希一致，0 缺失、0 多余、0 差异**；
- 含 `--include artifacts` 时：**149/149 文件一致**；
- 删除测试：基准中多出的 `obsolete.txt` 被正确删除；
- `--prune` 测试：目标机多余的 `stale-file.txt` 被删除；
- `.gitignore` 回退匹配（无 `.git` 的临时基准）可正确排除 `artifacts/` 与 `node_modules/`；
- `.claude/`、`node_modules/`、`dist/` 从未进入归档。

## 5. 已知边界

- 只传输文本里能表示的内容；`.gitignore` 命中的文件默认不传，目标机原有 ignored 文件不会被清理；
- 目标机的 ignored 目录（如旧的 `artifacts/`）在未 `--prune` 时会保留；
- 文件权限只保留 rwx 位，不保留属主、时间戳、扩展属性；
- 目标机需要 Node 18+；
- 若目标机不是基准项目、或已有本地修改，先 `--dry-run`，必要时 `--backup`；
- 这是“快照传输”，不提供历史版本、冲突合并或增量回滚。