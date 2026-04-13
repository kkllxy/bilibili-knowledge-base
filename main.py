"""
B站内容知识库系统 - CLI 主入口
支持：fetch / process / store / run / batch / query / list 命令
"""
import sys
import os
import logging
import argparse

import config

# 配置日志
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("main")


def cmd_fetch(args):
    """获取B站视频内容（字幕或音频）"""
    from bilibili_fetcher import get_bilibili_content

    content_type, content = get_bilibili_content(args.bv_id)
    try:
        if content_type == "subtitle":
            print(f"[字幕模式] 内容长度: {len(content)} 字符\n")
            print(content[:500])
            if len(content) > 500:
                print(f"... (共 {len(content)} 字符)")
        else:
            size_mb = os.path.getsize(content) / (1024 * 1024)
            print(f"[音频模式] 文件: {content} ({size_mb:.1f}MB)")
    finally:
        if content_type == "audio" and os.path.exists(content):
            os.remove(content)


def cmd_process(args):
    """调用 Omni API 处理内容"""
    from bilibili_fetcher import get_bilibili_content
    from omni_processor import process_with_omni

    content_type, content = get_bilibili_content(args.bv_id)
    try:
        result = process_with_omni(content_type, content)
        print(result)
    finally:
        if content_type == "audio" and os.path.exists(content):
            os.remove(content)
            logger.info(f"已清理临时文件: {content}")


def cmd_store(args):
    """获取内容 + 处理 + 导入知识库"""
    from bilibili_fetcher import get_bilibili_content
    from omni_processor import process_with_omni
    from knowledge_store import import_to_chroma

    content_type, content = get_bilibili_content(args.bv_id)
    try:
        structured_doc = process_with_omni(content_type, content)
        chunk_count = import_to_chroma(structured_doc, args.bv_id)
        print(f"导入完成: {chunk_count} 个文档片段 (BV号: {args.bv_id})")
    finally:
        if content_type == "audio" and os.path.exists(content):
            os.remove(content)


def cmd_run(args):
    """一键全流程：获取 → 处理 → 入库"""
    from bilibili_fetcher import get_bilibili_content
    from omni_processor import process_with_omni
    from knowledge_store import import_to_chroma

    content_type, content = get_bilibili_content(args.bv_id)
    print(f"[1/3] 获取内容完成 (类型: {content_type})")
    try:
        structured_doc = process_with_omni(content_type, content)
        print(f"[2/3] Omni 处理完成 ({len(structured_doc)} 字符)")

        chunk_count = import_to_chroma(structured_doc, args.bv_id)
        print(f"[3/3] 知识库导入完成 ({chunk_count} 个片段)")
    finally:
        if content_type == "audio" and os.path.exists(content):
            os.remove(content)


def cmd_batch(args):
    """批量处理多个BV号"""
    from bilibili_fetcher import get_bilibili_content
    from omni_processor import process_with_omni
    from knowledge_store import import_to_chroma

    results = {"success": 0, "failed": 0, "errors": []}

    for bv_id in args.bv_ids:
        content_type = None
        content = None
        try:
            print(f"\n--- 处理: {bv_id} ---")
            content_type, content = get_bilibili_content(bv_id)
            structured_doc = process_with_omni(content_type, content)
            chunk_count = import_to_chroma(structured_doc, bv_id)
            print(f"  成功: {chunk_count} 个片段")
            results["success"] += 1
        except Exception as e:
            print(f"  失败: {e}")
            results["failed"] += 1
            results["errors"].append(f"{bv_id}: {e}")
        finally:
            if content_type == "audio" and content and os.path.exists(content):
                os.remove(content)

    print(f"\n=== 批量处理完成 ===")
    print(f"成功: {results['success']}, 失败: {results['failed']}")
    if results["errors"]:
        print("失败列表:")
        for err in results["errors"]:
            print(f"  - {err}")


def cmd_query(args):
    """语义检索知识库"""
    from knowledge_store import query_knowledge

    results = query_knowledge(args.query, n_results=args.top_k)
    if not results:
        print("知识库为空或无匹配结果")
        return

    print(f"查询: \"{args.query}\"\n")
    for i, item in enumerate(results, 1):
        dist = item["distance"]
        print(f"[{i}] BV号: {item['bv_id']} | 片段: {item['chunk_index']} | 距离: {dist:.4f}")
        print(f"    {item['text'][:200]}")
        if len(item["text"]) > 200:
            print("    ...")
        print()


def cmd_list(args):
    """列出已导入的视频"""
    from knowledge_store import list_imported

    items = list_imported()
    if not items:
        print("知识库为空")
        return

    print(f"已导入 {len(items)} 个视频:\n")
    for item in items:
        print(f"  {item['bv_id']} - {item['chunk_count']} 个片段")
    print(f"\n总计: {sum(i['chunk_count'] for i in items)} 个文档片段")


def main():
    parser = argparse.ArgumentParser(
        description="B站内容知识库系统 - 基于Qwen-Omni + ChromaDB",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py run BV1xx411c7mD          # 一键全流程
  python main.py fetch BV1xx411c7mD        # 仅获取内容
  python main.py query "关键词"             # 语义检索
  python main.py batch BV1xx BV2yy BV3zz   # 批量处理
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # fetch
    p_fetch = subparsers.add_parser("fetch", help="获取B站视频内容")
    p_fetch.add_argument("bv_id", help="视频BV号")
    p_fetch.set_defaults(func=cmd_fetch)

    # process
    p_process = subparsers.add_parser("process", help="获取内容并调用Omni处理")
    p_process.add_argument("bv_id", help="视频BV号")
    p_process.set_defaults(func=cmd_process)

    # store
    p_store = subparsers.add_parser("store", help="获取+处理+导入知识库")
    p_store.add_argument("bv_id", help="视频BV号")
    p_store.set_defaults(func=cmd_store)

    # run (全流程)
    p_run = subparsers.add_parser("run", help="一键全流程: 获取→处理→入库")
    p_run.add_argument("bv_id", help="视频BV号")
    p_run.set_defaults(func=cmd_run)

    # batch
    p_batch = subparsers.add_parser("batch", help="批量处理多个BV号")
    p_batch.add_argument("bv_ids", nargs="+", help="多个视频BV号")
    p_batch.set_defaults(func=cmd_batch)

    # query
    p_query = subparsers.add_parser("query", help="语义检索知识库")
    p_query.add_argument("query", help="查询文本")
    p_query.add_argument("-k", "--top-k", type=int, default=5, help="返回结果数量")
    p_query.set_defaults(func=cmd_query)

    # list
    p_list = subparsers.add_parser("list", help="列出已导入的视频")
    p_list.set_defaults(func=cmd_list)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    # 验证配置
    # list 不需要任何 API key（仅读 ChromaDB 元数据）
    # query 需要 DashScope key（Embedding 调用）
    # 其他命令需要全部配置
    if args.command == "list":
        pass  # 无需校验
    elif args.command in ("query",):
        if not config.DASHSCOPE_API_KEY or config.DASHSCOPE_API_KEY == "your-dashscope-api-key":
            print("错误: DASHSCOPE_API_KEY 未配置", file=sys.stderr)
            sys.exit(1)
    else:
        try:
            config.validate_config()
        except ValueError as e:
            print(f"配置错误:\n{e}", file=sys.stderr)
            sys.exit(1)

    # 执行命令
    try:
        args.func(args)
    except KeyboardInterrupt:
        print("\n已中断")
        sys.exit(130)
    except Exception as e:
        logger.error(f"执行失败: {e}", exc_info=True)
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
