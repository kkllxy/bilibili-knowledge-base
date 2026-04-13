# B站内容知识库系统 - 设计文档

## 项目目标

构建一个工程级可运行的 B站内容知识库系统，基于「通义千问 Qwen-Omni API + ChromaDB 向量知识库」，
实现 B站视频内容（字幕/音频）自动获取 → Omni API 处理 → 向量知识库导入 的完整闭环。

## 用户故事

1. 作为用户，我输入一个 BV 号，系统自动获取视频字幕（优先）或音频
2. 作为用户，系统自动调用 Qwen-Omni API 对内容进行去冗余、知识点提炼
3. 作为用户，处理后的内容自动导入 ChromaDB 向量知识库，支持后续语义检索
4. 作为用户，我可以通过自然语言查询知识库中的内容

## 功能需求列表

### 核心功能
- **FR-1**: B站视频内容获取（字幕优先，音频兜底）
- **FR-2**: Qwen-Omni API 调用处理内容（去冗余、知识点提炼）
- **FR-3**: ChromaDB 向量知识库存储（持久化）
- **FR-4**: 知识库语义检索（query → top-k 结果）
- **FR-5**: 批量处理（多个 BV 号一键处理）

### 辅助功能
- **FR-6**: CLI 命令行交互（argparse）
- **FR-7**: 配置管理（.env 环境变量）
- **FR-8**: 临时文件清理
- **FR-9**: 日志记录（处理进度、错误信息）

## 非功能要求

- **NFR-1**: 安全性 - API 密钥不硬编码，通过 .env 管理
- **NFR-2**: 健壮性 - 完善的异常处理，网络失败自动重试
- **NFR-3**: 可维护性 - 模块化设计，每个功能独立模块
- **NFR-4**: 可配置性 - API 参数（temperature, top_p, model）可配置
- **NFR-5**: 性能 - 字幕路径 10 秒内完成，音频路径优化下载

## 技术架构

```
项目结构:
bilibili-knowledge-base/
├── .env                    # API 密钥配置
├── .gitignore              # 忽略 .env, chroma_db, temp_*
├── requirements.txt        # Python 依赖
├── config.py               # 配置管理（读取 .env）
├── bilibili_fetcher.py     # 模块1: B站内容获取
├── omni_processor.py       # 模块2: Omni API 处理
├── knowledge_store.py      # 模块3: ChromaDB 知识库
├── main.py                 # 主入口: CLI 命令行
├── test_modules.py         # 单元测试
├── chroma_db/              # ChromaDB 持久化存储（运行时生成）
└── docs/
    └── plans/              # 设计文档
```

### 模块职责

1. **config.py**: 集中管理配置，从 .env 加载 API 密钥、默认参数
2. **bilibili_fetcher.py**: B站 API 封装，字幕/音频获取逻辑
3. **omni_processor.py**: Qwen-Omni API 调用，内容处理 prompt 管理
4. **knowledge_store.py**: ChromaDB 封装，文档切片、向量存储、语义检索
5. **main.py**: CLI 入口，串联全流程，argparse 参数解析

### 数据流

```
BV号 → bilibili_fetcher → (subtitle_text | audio_path)
                                ↓
                        omni_processor → structured_doc
                                ↓
                     knowledge_store → ChromaDB (持久化)
                                ↓
                        query → ChromaDB → top-k 结果
```

## API 参数配置

| 参数 | 默认值 | 说明 |
|------|--------|------|
| model | qwen-omni-turbo | 速度快成本低 |
| temperature | 0.3 | 低温度保证精准 |
| top_p | 0.8 | 核采样 |
| embedding_model | text-embedding-v3 | 通义千问配套 Embedding |
| collection_name | bilibili_knowledge_base | ChromaDB 集合名 |

## 验收标准

1. `python main.py fetch BV1xx411c7mD` 成功获取内容
2. `python main.py process BV1xx411c7mD` 成功调用 Omni API 并输出整理文稿
3. `python main.py store BV1xx411c7mD` 成功导入 ChromaDB
4. `python main.py query "关键词"` 返回相关文档片段
5. `python main.py run BV1xx411c7mD` 一键全流程执行
6. `python main.py batch BV1xx BV2yy ...` 批量处理
7. 所有单元测试通过
8. 临时文件在处理后自动清理

## 范围外

- Web UI / API Server
- 用户认证系统
- 视频下载（仅提取音频流）
- 多语言支持（仅中文）
- 分布式部署
