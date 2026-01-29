"""
ETF智策AI智能体分析集群
包含宏观/趋势/流动性/风险控制智能体
"""

from deepseek_client import DeepSeekClient
from typing import Dict, Any, List
import time


class ETFStrategyAgents:
    """ETF策略AI智能体集合"""

    def __init__(self, model: str = "deepseek-chat"):
        self.model = model
        self.deepseek_client = DeepSeekClient(model=model)
        print(f"[ETF智策] AI智能体系统初始化 (模型: {model})")

    def _format_top_etfs(self, factors: List[Dict], key: str, top_n: int = 10, reverse: bool = True) -> str:
        valid = [f for f in factors if f.get('factors_json')]
        sorted_items = sorted(
            valid,
            key=lambda x: x['factors_json'].get(key, 0),
            reverse=reverse
        )[:top_n]
        lines = []
        for idx, item in enumerate(sorted_items, 1):
            factors_json = item.get('factors_json', {})
            lines.append(
                f"{idx}. {item.get('name', '')}({item.get('code', '')})"
                f" | {key}: {factors_json.get(key, 0):.2f}"
            )
        return "\n".join(lines)

    def macro_strategy_agent(self, benchmark_info: Dict, news_data: list) -> Dict[str, Any]:
        """宏观/策略智能体"""
        print("🌐 ETF宏观策略师正在分析...")
        time.sleep(1)

        news_summary = ""
        if news_data:
            news_summary = "\n【重要财经新闻】\n"
            for idx, news in enumerate(news_data[:20], 1):
                news_summary += f"{idx}. [{news.get('publish_time', '')}] {news.get('title', '')}\n"

        benchmark_summary = ""
        if benchmark_info:
            benchmark_summary = f"\n【基准指数】\n代码: {benchmark_info.get('code')} | 数据点: {benchmark_info.get('data_points', 0)}\n"

        prompt = f"""
你是一名资深宏观策略分析师，擅长从宏观环境和新闻中洞察ETF配置方向。

{benchmark_summary}
{news_summary}

请回答：
1. 当前宏观环境与指数趋势简评。
2. 政策/新闻对ETF配置的可能影响。
3. 推荐关注的ETF主题或风格（3-5条）。
4. 需要警惕的宏观风险。
"""

        messages = [
            {"role": "system", "content": "你是一名ETF宏观策略分析师。"},
            {"role": "user", "content": prompt}
        ]

        analysis = self.deepseek_client.call_api(messages, max_tokens=3000)
        print("  ✓ 宏观策略师分析完成")

        return {
            "agent_name": "宏观策略师",
            "agent_role": "分析宏观环境、指数趋势与ETF主题配置",
            "analysis": analysis,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }

    def trend_technical_agent(self, factors: List[Dict]) -> Dict[str, Any]:
        """趋势/技术智能体"""
        print("📈 ETF趋势技术师正在分析...")
        time.sleep(1)

        top_momentum = self._format_top_etfs(factors, 'return_1m', top_n=10, reverse=True)
        top_relative = self._format_top_etfs(factors, 'relative_strength_3m', top_n=10, reverse=True)
        slope_summary = self._format_top_etfs(factors, 'ma20_slope', top_n=10, reverse=True)

        prompt = f"""
你是一名ETF趋势技术分析师，擅长利用动量、均线斜率和相对强度判断趋势持续性。

【1月收益率TOP10】
{top_momentum}

【3月相对强度TOP10】
{top_relative}

【MA20斜率TOP10】
{slope_summary}

请给出：
1. 当前趋势较强的ETF类型及原因。
2. 趋势延续性判断（动量/均线/相对强度）。
3. 短线需回避的走势疲弱ETF特征。
"""

        messages = [
            {"role": "system", "content": "你是一名ETF趋势技术分析师。"},
            {"role": "user", "content": prompt}
        ]

        analysis = self.deepseek_client.call_api(messages, max_tokens=3000)
        print("  ✓ 趋势技术师分析完成")

        return {
            "agent_name": "趋势技术师",
            "agent_role": "评估动量、均线斜率与趋势延续",
            "analysis": analysis,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }

    def liquidity_structure_agent(self, factors: List[Dict]) -> Dict[str, Any]:
        """流动性/交易结构智能体"""
        print("💧 ETF流动性分析师正在分析...")
        time.sleep(1)

        top_volume = self._format_top_etfs(factors, 'avg_volume_20d', top_n=10, reverse=True)
        top_amount = self._format_top_etfs(factors, 'avg_amount_20d', top_n=10, reverse=True)
        vol_summary = self._format_top_etfs(factors, 'volatility_20d', top_n=10, reverse=True)

        prompt = f"""
你是一名ETF流动性与交易结构分析师，关注成交活跃度与潜在滑点风险。

【20日平均成交量TOP10】
{top_volume}

【20日平均成交额TOP10】
{top_amount}

【20日波动率TOP10】
{vol_summary}

请给出：
1. 流动性最佳的ETF类别与交易优势。
2. 波动与流动性的平衡评估。
3. 可能存在滑点风险或成交不足的提示。
"""

        messages = [
            {"role": "system", "content": "你是一名ETF流动性分析师。"},
            {"role": "user", "content": prompt}
        ]

        analysis = self.deepseek_client.call_api(messages, max_tokens=3000)
        print("  ✓ 流动性分析完成")

        return {
            "agent_name": "流动性分析师",
            "agent_role": "评估成交活跃度、波动与滑点风险",
            "analysis": analysis,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }

    def risk_control_agent(self, factors: List[Dict]) -> Dict[str, Any]:
        """风险控制智能体"""
        print("🛡️ ETF风险控制师正在分析...")
        time.sleep(1)

        high_drawdown = self._format_top_etfs(factors, 'max_drawdown_6m', top_n=10, reverse=False)
        high_vol = self._format_top_etfs(factors, 'volatility_20d', top_n=10, reverse=True)

        prompt = f"""
你是一名ETF风险控制专家，重点识别高回撤和高波动风险。

【近6个月最大回撤（最差）】
{high_drawdown}

【20日波动率TOP10】
{high_vol}

请给出：
1. 回撤过深或波动过大的ETF类别特征。
2. 风险控制建议（仓位、止损、规避）。
3. 当前环境下需要降低暴露的风险点。
"""

        messages = [
            {"role": "system", "content": "你是一名ETF风险控制专家。"},
            {"role": "user", "content": prompt}
        ]

        analysis = self.deepseek_client.call_api(messages, max_tokens=3000)
        print("  ✓ 风险控制分析完成")

        return {
            "agent_name": "风险控制师",
            "agent_role": "识别高波动/回撤风险并提供控制建议",
            "analysis": analysis,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }
