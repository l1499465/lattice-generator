"""
批量运行脚本
自动运行 configs/ 目录下的所有配置文件
"""
import sys
from pathlib import Path
import time

# 导入 run.py 的主函数
from run import main as run_single


def main():
    """批量运行所有配置"""
    print("=" * 80)
    print("批量网状结构生成")
    print("=" * 80)
    print()

    # 查找所有配置文件
    configs_dir = Path("configs")
    if not configs_dir.exists():
        print(f"❌ 配置目录不存在: {configs_dir}")
        return

    config_files = list(configs_dir.glob("*.json")) + list(configs_dir.glob("*.yaml"))

    if not config_files:
        print(f"❌ 未找到配置文件 (*.json 或 *.yaml) 在 {configs_dir}")
        return

    print(f"📂 找到 {len(config_files)} 个配置文件:")
    for i, cfg in enumerate(config_files, 1):
        print(f"  {i}. {cfg.name}")
    print()

    # 执行每个配置
    success_count = 0
    failed_configs = []

    for i, config_file in enumerate(config_files, 1):
        print(f"\n{'=' * 80}")
        print(f"处理配置 [{i}/{len(config_files)}]: {config_file.name}")
        print(f"{'=' * 80}")

        start_time = time.time()

        try:
            run_single(str(config_file))
            success_count += 1
            elapsed = time.time() - start_time
            print(f"\n✅ 配置 {config_file.name} 完成 (用时: {elapsed:.1f}秒)")
        except Exception as e:
            failed_configs.append(config_file.name)
            print(f"\n❌ 配置 {config_file.name} 失败: {e}")
            import traceback
            traceback.print_exc()

        print()

    # 总结
    print("\n" + "=" * 80)
    print("批量处理完成")
    print("=" * 80)
    print(f"成功: {success_count}/{len(config_files)}")
    if failed_configs:
        print(f"失败: {len(failed_configs)}")
        for name in failed_configs:
            print(f"  - {name}")
    print()


if __name__ == "__main__":
    main()
