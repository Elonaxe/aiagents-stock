"""
ETF智策报告PDF导出模块
"""

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.enums import TA_CENTER
from datetime import datetime
import os
import tempfile


class ETFStrategyPDFGenerator:
    """ETF智策报告PDF生成器"""

    def __init__(self):
        self.setup_fonts()

    def setup_fonts(self):
        try:
            font_paths = [
                'C:/Windows/Fonts/msyh.ttc',
                'C:/Windows/Fonts/simsun.ttc',
                'C:/Windows/Fonts/simhei.ttf',
            ]
            for font_path in font_paths:
                if os.path.exists(font_path):
                    try:
                        pdfmetrics.registerFont(TTFont('ChineseFont', font_path))
                        self.chinese_font = 'ChineseFont'
                        return
                    except Exception:
                        continue
            self.chinese_font = 'Helvetica'
        except Exception:
            self.chinese_font = 'Helvetica'

    def generate_pdf(self, result_data: dict, output_path: str = None) -> str:
        if output_path is None:
            temp_dir = tempfile.gettempdir()
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = os.path.join(temp_dir, f"ETF智策报告_{timestamp}.pdf")

        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=0.5 * inch,
            leftMargin=0.5 * inch,
            topMargin=0.5 * inch,
            bottomMargin=0.5 * inch
        )

        story = []
        story.extend(self._create_title_page(result_data))
        story.append(PageBreak())
        story.extend(self._create_summary_page(result_data))
        story.append(PageBreak())
        story.extend(self._create_recommendation_page(result_data))
        story.append(PageBreak())
        story.extend(self._create_agents_summary(result_data))

        doc.build(story)
        return output_path

    def _get_styles(self):
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(
            name='TitleCN',
            parent=styles['Title'],
            fontName=self.chinese_font,
            alignment=TA_CENTER
        ))
        styles.add(ParagraphStyle(
            name='HeadingCN',
            parent=styles['Heading2'],
            fontName=self.chinese_font
        ))
        styles.add(ParagraphStyle(
            name='BodyCN',
            parent=styles['BodyText'],
            fontName=self.chinese_font,
            leading=16
        ))
        return styles

    def _create_title_page(self, data: dict):
        styles = self._get_styles()
        elements = []
        elements.append(Spacer(1, 2 * inch))
        elements.append(Paragraph("ETF智策分析报告", styles['TitleCN']))
        elements.append(Spacer(1, 0.4 * inch))
        elements.append(Paragraph("AI驱动的ETF多智能体研判系统", styles['HeadingCN']))
        elements.append(Spacer(1, 1 * inch))

        timestamp = data.get('timestamp', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        info_text = (
            f"<para align=center>生成时间: {timestamp}<br/>"
            "分析维度: 宏观·趋势·流动性·风险</para>"
        )
        elements.append(Paragraph(info_text, styles['BodyCN']))
        elements.append(Spacer(1, 0.8 * inch))
        disclaimer = Paragraph(
            "<para align=center><i>本报告由AI自动生成，仅供参考，不构成投资建议。</i></para>",
            styles['BodyCN']
        )
        elements.append(disclaimer)
        return elements

    def _create_summary_page(self, data: dict):
        styles = self._get_styles()
        elements = []
        elements.append(Paragraph("一、综合研判摘要", styles['HeadingCN']))
        elements.append(Spacer(1, 0.2 * inch))
        report = data.get('comprehensive_report', '') or '暂无综合研判内容'
        elements.append(Paragraph(report.replace('\n', '<br/>'), styles['BodyCN']))
        return elements

    def _create_recommendation_page(self, data: dict):
        styles = self._get_styles()
        elements = []
        elements.append(Paragraph("二、ETF推荐与风险提示", styles['HeadingCN']))
        elements.append(Spacer(1, 0.2 * inch))
        prediction_text = data.get('final_predictions', {}).get('prediction_text', '')
        if not prediction_text:
            prediction_text = '暂无推荐内容。'
        elements.append(Paragraph(prediction_text.replace('\n', '<br/>'), styles['BodyCN']))
        return elements

    def _create_agents_summary(self, data: dict):
        styles = self._get_styles()
        elements = []
        elements.append(Paragraph("三、智能体分析摘要", styles['HeadingCN']))
        elements.append(Spacer(1, 0.2 * inch))
        agents = data.get('agents_analysis', {})
        for key, agent in agents.items():
            elements.append(Paragraph(f"【{agent.get('agent_name', key)}】", styles['HeadingCN']))
            elements.append(Paragraph(agent.get('analysis', '').replace('\n', '<br/>'), styles['BodyCN']))
            elements.append(Spacer(1, 0.2 * inch))
        return elements
