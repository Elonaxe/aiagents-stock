"""
ETF智策UI界面模块
展示ETF策略分析结果
"""

import base64
import json
import time
from datetime import datetime

import pandas as pd
import streamlit as st

from etf_strategy_data import ETFStrategyDataFetcher
from etf_strategy_engine import ETFStrategyEngine
from etf_strategy_pdf import ETFStrategyPDFGenerator
from etf_strategy_db import ETFStrategyDatabase
from etf_strategy_scheduler import etf_strategy_scheduler
from model_config import model_options as app_model_options


def _parse_json_field(value, default):
    try:
        if isinstance(value, (dict, list)):
            return value
        if value is None:
            return default
        if isinstance(value, str):
            v = value.strip()
            if not v:
                return default
            return json.loads(v)
        return default
    except Exception:
        return default


def display_etf_strategy():
    st.markdown(
        """
    <div class="top-nav">
        <h1 class="nav-title">📌 ETF智策</h1>
        <p class="nav-subtitle">ETF Multi-Agent Strategy | 趋势·流动性·风险·宏观</p>
    </div>
    """,
        unsafe_allow_html=True,
    )

    st.markdown("---")
    tab1, tab2 = st.tabs(["📊 ETF智策分析", "📋 历史报告"])

    with tab1:
        display_analysis_tab()

    with tab2:
        display_history_tab()


def display_analysis_tab():
    display_scheduler_settings()

    with st.expander("💡 ETF智策系统介绍", expanded=False):
        st.markdown(
            """
        ### 🌟 系统特色
        **ETF智策**是基于多AI智能体的ETF策略分析系统，综合宏观、趋势、流动性与风险四大维度。

        ### 🤖 AI智能体团队
        1. **🌐 宏观策略师**：解读宏观环境与新闻主题
        2. **📈 趋势技术师**：评估动量、均线与相对强度
        3. **💧 流动性分析师**：评估成交活跃度与滑点风险
        4. **🛡️ 风险控制师**：识别高波动与高回撤ETF
        """
        )

    st.markdown("---")

    col1, col2, col3 = st.columns([2, 2, 2])
    with col1:
        selected_model = st.selectbox(
            "AI模型",
            list(app_model_options.keys()),
            format_func=lambda x: app_model_options[x],
            help="Reasoner模型提供更强的推理能力",
        )

    with col2:
        st.write("")
        st.write("")
        analyze_button = st.button("🚀 开始ETF智策分析", type="primary", width="content")

    with col3:
        st.write("")
        st.write("")
        if st.button("🔄 清除结果", width="content"):
            if "etf_strategy_result" in st.session_state:
                del st.session_state.etf_strategy_result
            st.success("已清除分析结果")
            st.rerun()

    st.markdown("---")

    if analyze_button:
        if "etf_strategy_result" in st.session_state:
            del st.session_state.etf_strategy_result
        run_etf_strategy_analysis(selected_model)

    if "etf_strategy_result" in st.session_state:
        result = st.session_state.etf_strategy_result
        if result.get("success"):
            display_analysis_results(result)
        else:
            st.error(f"❌ 分析失败: {result.get('error', '未知错误')}")


def run_etf_strategy_analysis(model: str):
    with st.spinner("📡 正在获取ETF数据..."):
        fetcher = ETFStrategyDataFetcher()
        data = fetcher.get_all_etf_data()

    if not data.get("success"):
        st.error(f"❌ 数据获取失败: {data.get('error', '未知错误')}")
        return

    with st.spinner("🤖 AI智能体分析中..."):
        engine = ETFStrategyEngine(model=model)
        result = engine.run_comprehensive_analysis(data)

    st.session_state.etf_strategy_result = result
    st.success("✅ ETF智策分析完成")


def display_analysis_results(result: dict):
    st.markdown("### 🏆 推荐ETF列表")
    predictions = result.get("final_predictions", {})
    top_list = predictions.get("top_recommendations", [])

    if top_list:
        rows = []
        for item in top_list:
            factors = item.get('factors', {})
            rows.append({
                'ETF代码': item.get('code'),
                'ETF名称': item.get('name'),
                '评分': f"{item.get('score', 0):.2f}",
                '1月收益率(%)': f"{factors.get('return_1m', 0):.2f}",
                '相对强度(%)': f"{factors.get('relative_strength_3m', 0):.2f}",
                '20日波动(%)': f"{factors.get('volatility_20d', 0):.2f}",
                '6月回撤(%)': f"{factors.get('max_drawdown_6m', 0):.2f}",
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True)
    else:
        st.info("暂无推荐ETF列表")

    st.markdown("---")
    st.markdown("### 📌 AI综合研判")
    st.write(result.get('comprehensive_report', '暂无综合研判'))

    st.markdown("---")
    st.markdown("### 🤖 智能体分析摘要")
    agents = result.get('agents_analysis', {})
    for key, agent in agents.items():
        with st.expander(f"{agent.get('agent_name', key)}", expanded=False):
            st.write(agent.get('analysis', '暂无分析内容'))

    st.markdown("---")
    st.markdown("### 📑 ETF推荐与风险提示")
    st.write(result.get('final_predictions', {}).get('prediction_text', '暂无推荐内容'))

    display_pdf_export(result)


def display_pdf_export(result: dict):
    st.markdown("---")
    st.markdown("### 📄 导出PDF报告")
    if st.button("📥 导出ETF智策PDF", width='content'):
        with st.spinner("生成PDF中..."):
            generator = ETFStrategyPDFGenerator()
            pdf_path = generator.generate_pdf(result)

            with open(pdf_path, "rb") as pdf_file:
                pdf_bytes = pdf_file.read()
            b64 = base64.b64encode(pdf_bytes).decode()
            href = f'<a href="data:application/octet-stream;base64,{b64}" download="ETF智策报告.pdf">点击下载PDF报告</a>'
            st.markdown(href, unsafe_allow_html=True)


def display_history_tab():
    st.markdown("### 📋 ETF智策历史报告")
    st.markdown("查看和管理历史分析报告")

    try:
        engine = ETFStrategyEngine()
        reports = engine.get_historical_reports(limit=20)

        if reports.empty:
            st.info("📝 暂无历史报告")
            return

        st.success(f"📊 共找到 {len(reports)} 份历史报告")
        for _, report in reports.iterrows():
            report_id = report.get('id')
            created_at = report.get('created_at', '')
            summary = report.get('summary', 'ETF智策分析报告')
            with st.container():
                st.markdown(f"**📊 报告 #{report_id}**")
                st.caption(f"生成时间: {created_at}")
                st.markdown(f"摘要: {summary}")
                if st.button(f"查看详情 #{report_id}", key=f"etf_report_{report_id}"):
                    st.session_state.etf_selected_report_id = report_id

        if 'etf_selected_report_id' in st.session_state:
            report_id = st.session_state.etf_selected_report_id
            selected_report = engine.database.get_analysis_report(report_id)
            if selected_report:
                st.markdown("---")
                st.markdown(f"## 📄 ETF智策报告 #{report_id}")
                st.write(selected_report.get('analysis_content', ''))
                st.write(selected_report.get('summary', ''))

    except Exception as e:
        st.error(f"获取历史报告失败: {e}")


def display_scheduler_settings():
    with st.expander("⏰ 定时任务设置", expanded=False):
        col1, col2 = st.columns([1, 1])
        with col1:
            pre_time = st.text_input("盘前分析时间 (HH:MM)", value=etf_strategy_scheduler.pre_market_time)
        with col2:
            post_time = st.text_input("盘后分析时间 (HH:MM)", value=etf_strategy_scheduler.post_market_time)

        col3, col4 = st.columns([1, 1])
        with col3:
            if st.button("▶️ 启动ETF定时分析", width='content'):
                success = etf_strategy_scheduler.start(pre_time, post_time)
                if success:
                    st.success("ETF定时分析已启动")
                else:
                    st.warning("ETF定时分析已在运行")
        with col4:
            if st.button("⏹️ 停止ETF定时分析", width='content'):
                success = etf_strategy_scheduler.stop()
                if success:
                    st.success("ETF定时分析已停止")
                else:
                    st.warning("ETF定时分析未运行")

        if etf_strategy_scheduler.running:
            st.info(f"定时任务运行中 | 盘前: {etf_strategy_scheduler.pre_market_time} | 盘后: {etf_strategy_scheduler.post_market_time}")
        else:
            st.info("定时任务未运行")
