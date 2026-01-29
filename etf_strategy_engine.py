"""
ETF智策综合研判引擎
整合ETF数据与多智能体分析输出推荐列表
"""

from typing import Dict, Any, List
import logging
import time
import json
import pandas as pd

from deepseek_client import DeepSeekClient
from etf_strategy_agents import ETFStrategyAgents
from etf_strategy_db import ETFStrategyDatabase


class ETFStrategyEngine:
    """ETF策略综合研判引擎"""

    def __init__(self, model: str = "deepseek-chat"):
        self.model = model
        self.agents = ETFStrategyAgents(model=model)
        self.deepseek_client = DeepSeekClient(model=model)
        self.database = ETFStrategyDatabase()
        self.logger = logging.getLogger(__name__)
        if not self.logger.handlers:
            logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(levelname)s %(name)s: %(message)s')
        print(f"[ETF智策引擎] 初始化完成 (模型: {model})")

    def run_comprehensive_analysis(self, data: Dict) -> Dict[str, Any]:
        """运行ETF综合分析流程"""
        print("\n" + "=" * 60)
        print("🚀 ETF智策综合分析系统启动")
        print("=" * 60)

        results = {
            "success": False,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "agents_analysis": {},
            "comprehensive_report": "",
            "final_predictions": {}
        }

        try:
            print("\n[阶段1] AI智能体分析集群工作中...")
            print("-" * 60)

            factors = data.get("factors", [])

            agents_results = {
                "macro": self.agents.macro_strategy_agent(
                    benchmark_info=data.get("benchmark", {}),
                    news_data=data.get("news", [])
                ),
                "trend": self.agents.trend_technical_agent(factors),
                "liquidity": self.agents.liquidity_structure_agent(factors),
                "risk": self.agents.risk_control_agent(factors)
            }

            results["agents_analysis"] = agents_results
            print("\n✓ 所有智能体分析完成")

            print("\n[阶段2] 综合研判引擎工作中...")
            print("-" * 60)
            comprehensive_report = self._conduct_comprehensive_discussion(agents_results)
            results["comprehensive_report"] = comprehensive_report
            print("✓ 综合研判完成")

            print("\n[阶段3] 生成最终推荐...")
            print("-" * 60)
            predictions = self._generate_final_recommendations(data, factors, comprehensive_report)
            results["final_predictions"] = predictions
            print("✓ 推荐生成完成")

            results["success"] = True

            print("\n[阶段4] 保存分析报告...")
            print("-" * 60)
            try:
                report_id = self.save_analysis_report(results, data)
                results["report_id"] = report_id
                print(f"✓ 分析报告已保存 (ID: {report_id})")
                saved_report = self.database.get_analysis_report(report_id)
                if saved_report:
                    results["saved_report"] = saved_report
            except Exception as e:
                print(f"⚠ 保存分析报告失败: {e}")
                self.logger.error(f"[ETF智策引擎] 保存分析报告失败: {e}")

            print("\n" + "=" * 60)
            print("✓ ETF智策综合分析完成！")
            print("=" * 60 + "\n")

            return results

        except Exception as e:
            print(f"[ETF智策引擎] ✗ 综合分析失败: {e}")
            results["error"] = str(e)
            return results

    def _generate_final_recommendations(self, data: Dict, factors: List[Dict], comprehensive_report: str) -> Dict[str, Any]:
        """生成ETF推荐列表"""
        scores = []
        for item in factors:
            f = item.get('factors_json', {})
            if not f:
                continue
            score = (
                f.get('return_1m', 0) * 0.4 +
                f.get('relative_strength_3m', 0) * 0.3 +
                f.get('ma20_slope', 0) * 0.2 -
                f.get('volatility_20d', 0) * 0.05 -
                abs(f.get('max_drawdown_6m', 0)) * 0.05
            )
            scores.append({
                'code': item.get('code'),
                'name': item.get('name'),
                'score': score,
                'factors': f
            })

        scores = sorted(scores, key=lambda x: x['score'], reverse=True)
        top_recommendations = scores[:10]

        prompt = f"""
你是ETF策略组合经理，请基于以下信息生成最终推荐：

综合研判摘要:
{comprehensive_report}

候选ETF评分(Top10):
{json.dumps(top_recommendations, ensure_ascii=False, indent=2)}

请输出：
1. 推荐ETF代码和名称（5-8只）
2. 每只ETF的推荐理由（趋势/动量/流动性/风险）
3. 风险提示与回撤控制建议
4. 建议买入区间与止损区间（给出区间建议即可）
"""

        messages = [
            {"role": "system", "content": "你是一名ETF组合经理，负责给出可执行的ETF推荐与风险提示。"},
            {"role": "user", "content": prompt}
        ]

        prediction_text = self.deepseek_client.call_api(messages, max_tokens=3500)

        return {
            'prediction_text': prediction_text,
            'top_recommendations': top_recommendations
        }

    def _conduct_comprehensive_discussion(self, agents_results: Dict[str, Any]) -> str:
        """综合研判"""
        prompt = """
你是ETF智策综合研判官，请整合四位智能体的分析意见，形成一份简洁的ETF策略共识。

请输出：
- 当前市场ETF策略主线
- 值得关注的ETF类型与原因
- 风险提示
"""

        summary_parts = []
        for agent_key, result in agents_results.items():
            analysis = result.get('analysis', '')
            summary_parts.append(f"【{result.get('agent_name')}】\n{analysis}\n")

        combined_prompt = prompt + "\n" + "\n".join(summary_parts)
        messages = [
            {"role": "system", "content": "你是一名ETF策略综合研判官。"},
            {"role": "user", "content": combined_prompt}
        ]

        return self.deepseek_client.call_api(messages, max_tokens=3000)

    def save_analysis_report(self, results: Dict, data: Dict) -> int:
        """保存分析报告到数据库"""
        report_data = {
            'analysis_date': results.get('timestamp', time.strftime("%Y-%m-%d %H:%M:%S")),
            'data_date_range': data.get('workday', {}).get('last_workday', ''),
            'analysis_content': results.get('comprehensive_report', ''),
            'recommended_etfs': results.get('final_predictions', {}).get('top_recommendations', []),
            'summary': results.get('final_predictions', {}).get('prediction_text', '')[:200],
            'confidence_score': 0.7,
            'risk_level': '中等',
            'investment_horizon': '中短期',
            'market_outlook': '谨慎乐观'
        }

        return self.database.save_analysis_report(report_data)

    def get_historical_reports(self, limit: int = 20) -> pd.DataFrame:
        """获取历史报告"""
        return self.database.get_historical_reports(limit)
