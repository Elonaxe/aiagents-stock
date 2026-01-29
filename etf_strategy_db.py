"""
ETF智策数据库模块
用于存储ETF策略原始数据、因子快照和分析报告
"""

import sqlite3
from datetime import datetime
import json
import pandas as pd
import logging
from typing import Optional


class ETFStrategyDatabase:
    """ETF智策数据库管理类"""

    def __init__(self, db_path: str = 'etf_strategy.db'):
        self.db_path = db_path
        self.logger = logging.getLogger(__name__)
        if not self.logger.handlers:
            logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(levelname)s %(name)s: %(message)s')
        self.init_database()

    def get_connection(self):
        """获取数据库连接"""
        return sqlite3.connect(self.db_path)

    def init_database(self):
        """初始化数据库表"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute('''
        CREATE TABLE IF NOT EXISTS etf_raw_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data_date TEXT NOT NULL,
            etf_code TEXT NOT NULL,
            etf_name TEXT,
            open REAL,
            close REAL,
            high REAL,
            low REAL,
            volume REAL,
            amount REAL,
            data_type TEXT,
            data_version INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(data_date, etf_code, data_type)
        )
        ''')

        cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_etf_raw_date ON etf_raw_data(data_date)
        ''')
        cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_etf_code ON etf_raw_data(etf_code)
        ''')
        cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_etf_data_type ON etf_raw_data(data_type)
        ''')

        cursor.execute('''
        CREATE TABLE IF NOT EXISTS etf_factor_snapshot (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            snapshot_date TEXT NOT NULL,
            etf_code TEXT NOT NULL,
            etf_name TEXT,
            factors_json TEXT,
            data_version INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(snapshot_date, etf_code)
        )
        ''')

        cursor.execute('''
        CREATE TABLE IF NOT EXISTS etf_analysis_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            analysis_date TEXT NOT NULL,
            data_date_range TEXT,
            analysis_content TEXT,
            recommended_etfs TEXT,
            summary TEXT,
            confidence_score REAL,
            risk_level TEXT,
            investment_horizon TEXT,
            market_outlook TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        ''')

        cursor.execute('''
        CREATE TABLE IF NOT EXISTS etf_tracking (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            analysis_id INTEGER,
            etf_code TEXT NOT NULL,
            etf_name TEXT,
            recommended_date TEXT,
            recommended_price REAL,
            target_price REAL,
            stop_loss_price REAL,
            current_price REAL,
            profit_loss_pct REAL,
            status TEXT,
            notes TEXT,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (analysis_id) REFERENCES etf_analysis_reports (id)
        )
        ''')

        cursor.execute('''
        CREATE TABLE IF NOT EXISTS data_versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data_type TEXT NOT NULL,
            data_date TEXT NOT NULL,
            version INTEGER NOT NULL,
            status TEXT DEFAULT 'active',
            fetch_success BOOLEAN DEFAULT 1,
            error_message TEXT,
            record_count INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(data_type, data_date, version)
        )
        ''')

        conn.commit()
        conn.close()

        self.logger.info("[ETF智策] 数据库初始化完成")

    def save_raw_data(self, data_date: str, data_type: str, data_df: pd.DataFrame, version: Optional[int] = None) -> int:
        """保存原始数据"""
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            if version is None:
                cursor.execute('''
                SELECT COALESCE(MAX(version), 0) + 1
                FROM data_versions
                WHERE data_type = ? AND data_date = ?
                ''', (data_type, data_date))
                version = cursor.fetchone()[0]

            if data_type == 'etf_kline':
                self._save_etf_kline(cursor, data_date, data_df, version)
            elif data_type == 'etf_factors':
                self._save_etf_factors(cursor, data_date, data_df, version)

            cursor.execute('''
            INSERT OR REPLACE INTO data_versions
            (data_type, data_date, version, status, fetch_success, record_count)
            VALUES (?, ?, ?, 'active', 1, ?)
            ''', (data_type, data_date, version, len(data_df)))

            conn.commit()
            self.logger.info(f"[ETF智策] 保存{data_type}数据成功 (日期: {data_date}, 版本: {version}, 记录数: {len(data_df)})")
            return version

        except Exception as e:
            conn.rollback()
            cursor.execute('''
            INSERT OR REPLACE INTO data_versions
            (data_type, data_date, version, status, fetch_success, error_message, record_count)
            VALUES (?, ?, ?, 'failed', 0, ?, 0)
            ''', (data_type, data_date, version or 1, str(e)))
            conn.commit()
            self.logger.error(f"[ETF智策] 保存{data_type}数据失败: {e}")
            raise
        finally:
            conn.close()

    def _save_etf_kline(self, cursor, data_date: str, data_df: pd.DataFrame, version: int):
        """保存ETF K线数据"""
        for _, row in data_df.iterrows():
            cursor.execute('''
            INSERT OR REPLACE INTO etf_raw_data
            (data_date, etf_code, etf_name, open, close, high, low, volume, amount, data_type, data_version)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                data_date,
                row.get('code'),
                row.get('name'),
                row.get('open'),
                row.get('close'),
                row.get('high'),
                row.get('low'),
                row.get('volume'),
                row.get('amount'),
                row.get('data_type', 'day'),
                version
            ))

    def _save_etf_factors(self, cursor, data_date: str, data_df: pd.DataFrame, version: int):
        """保存ETF因子快照"""
        for _, row in data_df.iterrows():
            factors_json = row.get('factors_json')
            if isinstance(factors_json, (dict, list)):
                factors_json = json.dumps(factors_json, ensure_ascii=False)

            cursor.execute('''
            INSERT OR REPLACE INTO etf_factor_snapshot
            (snapshot_date, etf_code, etf_name, factors_json, data_version)
            VALUES (?, ?, ?, ?, ?)
            ''', (
                data_date,
                row.get('code'),
                row.get('name'),
                factors_json,
                version
            ))

    def save_analysis_report(self, report_data: dict) -> int:
        """保存分析报告"""
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute('''
            INSERT INTO etf_analysis_reports
            (analysis_date, data_date_range, analysis_content, recommended_etfs,
             summary, confidence_score, risk_level, investment_horizon, market_outlook)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                report_data.get('analysis_date', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
                report_data.get('data_date_range', ''),
                report_data.get('analysis_content', ''),
                json.dumps(report_data.get('recommended_etfs', []), ensure_ascii=False),
                report_data.get('summary', ''),
                report_data.get('confidence_score', 0),
                report_data.get('risk_level', '中等'),
                report_data.get('investment_horizon', '中短期'),
                report_data.get('market_outlook', '谨慎')
            ))

            report_id = cursor.lastrowid
            conn.commit()
            self.logger.info(f"[ETF智策] 分析报告保存成功 (ID: {report_id})")
            return report_id

        except Exception as e:
            conn.rollback()
            self.logger.error(f"[ETF智策] 保存分析报告失败: {e}")
            raise
        finally:
            conn.close()

    def get_analysis_report(self, report_id: int):
        """获取分析报告详情"""
        conn = self.get_connection()
        try:
            df = pd.read_sql_query(
                "SELECT * FROM etf_analysis_reports WHERE id = ?",
                conn,
                params=(report_id,)
            )
            if df.empty:
                return None
            return df.iloc[0].to_dict()
        finally:
            conn.close()

    def get_latest_data(self, data_type: str, data_date: Optional[str] = None) -> pd.DataFrame:
        """获取最新数据"""
        conn = self.get_connection()
        try:
            if data_type == 'etf_kline':
                query = "SELECT * FROM etf_raw_data"
            elif data_type == 'etf_factors':
                query = "SELECT * FROM etf_factor_snapshot"
            else:
                return pd.DataFrame()

            params = []
            if data_date:
                if data_type == 'etf_kline':
                    query += " WHERE data_date = ?"
                else:
                    query += " WHERE snapshot_date = ?"
                params.append(data_date)

            query += " ORDER BY created_at DESC"

            return pd.read_sql_query(query, conn, params=params)
        finally:
            conn.close()

    def get_historical_reports(self, limit: int = 20) -> pd.DataFrame:
        """获取历史报告列表"""
        conn = self.get_connection()
        try:
            return pd.read_sql_query(
                "SELECT * FROM etf_analysis_reports ORDER BY created_at DESC LIMIT ?",
                conn,
                params=(limit,)
            )
        finally:
            conn.close()
