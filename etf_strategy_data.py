"""
ETF智策数据采集模块
使用TDX API获取ETF列表、K线、实时行情和交易日信息
"""

import logging
import os
import time
from datetime import datetime
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
import requests
from dotenv import load_dotenv

from config import TDX_CONFIG
from etf_strategy_db import ETFStrategyDatabase
from sector_strategy_data import SectorStrategyDataFetcher

# 加载环境变量
load_dotenv()


class ETFStrategyDataFetcher:
    """ETF策略数据获取类"""

    def __init__(self, base_url: Optional[str] = None):
        self.max_retries = 3
        self.retry_delay = 2
        self.request_delay = 1
        self.timeout = 10
        self.logger = logging.getLogger(__name__)
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

        if base_url is None:
            base_url = TDX_CONFIG.get('base_url', os.getenv('TDX_BASE_URL', 'http://127.0.0.1:5000'))
        self.base_url = base_url.rstrip('/')

        self.database = ETFStrategyDatabase()
        self.sector_fetcher = SectorStrategyDataFetcher()

        self.logger.info(f"[ETF智策] 数据获取器初始化完成，TDX地址: {self.base_url}")

    def _safe_request(self, url: str, params: Optional[dict] = None) -> dict:
        for attempt in range(self.max_retries):
            try:
                response = requests.get(url, params=params, timeout=self.timeout)
                response.raise_for_status()
                time.sleep(self.request_delay)
                return response.json()
            except Exception as e:
                if attempt < self.max_retries - 1:
                    self.logger.warning(f"请求失败，{self.retry_delay}秒后重试... ({attempt + 1}/{self.max_retries})")
                    time.sleep(self.retry_delay)
                else:
                    self.logger.error(f"请求失败，已达最大重试次数: {e}")
                    raise

    def _normalize_price(self, value: float) -> float:
        if value is None:
            return 0.0
        try:
            value = float(value)
        except (TypeError, ValueError):
            return 0.0
        return value / 1000 if value > 1000 else value

    def _normalize_amount(self, value: float) -> float:
        if value is None:
            return 0.0
        try:
            value = float(value)
        except (TypeError, ValueError):
            return 0.0
        return value / 1000 if value > 1000 else value

    def get_workday_info(self, date: Optional[str] = None) -> Dict:
        """获取交易日信息"""
        if date is None:
            date = datetime.now().strftime('%Y-%m-%d')
        url = f"{self.base_url}/api/workday"
        params = {'date': date}
        try:
            result = self._safe_request(url, params=params)
            data = result.get('data', result)
            return {
                'date': date,
                'is_workday': data.get('is_workday', data.get('workday', True)),
                'last_workday': data.get('last_workday', data.get('last_trading_day', date)),
            }
        except Exception as e:
            self.logger.warning(f"获取交易日失败，使用当前日期: {e}")
            return {'date': date, 'is_workday': True, 'last_workday': date}

    def get_etf_list(self) -> List[Dict]:
        """获取ETF列表"""
        endpoints = ["/api/etf", "/api/etf-codes"]
        for endpoint in endpoints:
            try:
                url = f"{self.base_url}{endpoint}"
                result = self._safe_request(url)
                data = result.get('data', result)
                if isinstance(data, dict):
                    data = data.get('List') or data.get('list') or []
                if isinstance(data, list) and data:
                    etfs = []
                    for item in data:
                        code = item.get('code') or item.get('Code') or item.get('证券代码')
                        name = item.get('name') or item.get('Name') or item.get('证券简称')
                        if code:
                            etfs.append({'code': str(code), 'name': name or ''})
                    if etfs:
                        return etfs
            except Exception as e:
                self.logger.warning(f"获取ETF列表失败({endpoint}): {e}")
        return []

    def get_kline(self, code: str, kline_type: str = 'day') -> pd.DataFrame:
        """获取ETF K线数据"""
        url = f"{self.base_url}/api/kline"
        params = {'code': code, 'type': kline_type}
        result = self._safe_request(url, params=params)
        data = result.get('data', result)
        if isinstance(data, dict):
            data = data.get('List') or data.get('list') or []

        rows = []
        for item in data:
            rows.append({
                'date': item.get('date') or item.get('Time', '').split('T')[0],
                'open': self._normalize_price(item.get('open') or item.get('Open')),
                'close': self._normalize_price(item.get('close') or item.get('Close')),
                'high': self._normalize_price(item.get('high') or item.get('High')),
                'low': self._normalize_price(item.get('low') or item.get('Low')),
                'volume': item.get('volume') or item.get('Volume') or 0,
                'amount': self._normalize_amount(item.get('amount') or item.get('Amount') or 0),
            })

        df = pd.DataFrame(rows)
        if df.empty:
            return df
        df['date'] = pd.to_datetime(df['date'])
        df = df.sort_values('date').reset_index(drop=True)
        return df

    def get_index_kline(self, code: str, kline_type: str = 'day') -> pd.DataFrame:
        """获取指数K线数据"""
        endpoints = ["/api/index", "/api/kline"]
        for endpoint in endpoints:
            try:
                url = f"{self.base_url}{endpoint}"
                result = self._safe_request(url, params={'code': code, 'type': kline_type})
                data = result.get('data', result)
                if isinstance(data, dict):
                    data = data.get('List') or data.get('list') or []
                if not data:
                    continue
                rows = []
                for item in data:
                    rows.append({
                        'date': item.get('date') or item.get('Time', '').split('T')[0],
                        'close': self._normalize_price(item.get('close') or item.get('Close')),
                    })
                df = pd.DataFrame(rows)
                if df.empty:
                    continue
                df['date'] = pd.to_datetime(df['date'])
                return df.sort_values('date').reset_index(drop=True)
            except Exception as e:
                self.logger.warning(f"获取指数数据失败({endpoint}): {e}")
        return pd.DataFrame()

    def get_realtime_quote(self, code: str) -> Optional[Dict]:
        """获取实时行情"""
        try:
            url = f"{self.base_url}/api/quote"
            result = self._safe_request(url, params={'code': code})
            if result.get('code', 0) != 0:
                return None
            data_list = result.get('data', [])
            if not data_list:
                return None
            quote = data_list[0]
            k_data = quote.get('K', {})
            return {
                'code': code,
                'price': self._normalize_price(k_data.get('Close') or k_data.get('close')),
                'open': self._normalize_price(k_data.get('Open') or k_data.get('open')),
                'high': self._normalize_price(k_data.get('High') or k_data.get('high')),
                'low': self._normalize_price(k_data.get('Low') or k_data.get('low')),
                'pre_close': self._normalize_price(k_data.get('Last') or k_data.get('last')),
                'volume': quote.get('TotalHand', 0),
                'amount': self._normalize_amount(quote.get('Amount', 0)),
                'update_time': datetime.fromtimestamp(int(quote.get('ServerTime', 0))).strftime('%Y-%m-%d %H:%M:%S'),
            }
        except Exception as e:
            self.logger.error(f"获取实时行情失败 {code}: {e}")
            return None

    def calculate_factors(self, kline_df: pd.DataFrame, benchmark_df: Optional[pd.DataFrame] = None) -> Dict:
        """计算ETF因子"""
        if kline_df is None or kline_df.empty:
            return {}

        df = kline_df.copy()
        df['close'] = pd.to_numeric(df['close'], errors='coerce')
        df['return'] = df['close'].pct_change()

        def _period_return(days: int) -> float:
            if len(df) <= days:
                return 0.0
            return (df['close'].iloc[-1] / df['close'].iloc[-days - 1] - 1) * 100

        def _ma_slope(window: int, slope_days: int = 5) -> float:
            if len(df) < window + slope_days:
                return 0.0
            ma = df['close'].rolling(window=window).mean()
            recent = ma.dropna().iloc[-slope_days:]
            if len(recent) < slope_days:
                return 0.0
            x = np.arange(len(recent))
            slope = np.polyfit(x, recent.values, 1)[0]
            return slope

        volatility = df['return'].rolling(window=20).std().iloc[-1]
        if pd.isna(volatility):
            volatility = 0.0

        drawdown_window = df.tail(120).copy()
        if drawdown_window.empty:
            max_drawdown = 0.0
        else:
            cumulative = drawdown_window['close'].cummax()
            drawdown = (drawdown_window['close'] / cumulative - 1)
            max_drawdown = drawdown.min() * 100

        liquidity_volume = df['volume'].tail(20).mean() if 'volume' in df.columns else 0
        liquidity_amount = df['amount'].tail(20).mean() if 'amount' in df.columns else 0

        relative_strength = 0.0
        if benchmark_df is not None and not benchmark_df.empty:
            merged = pd.merge(df[['date', 'close']], benchmark_df[['date', 'close']], on='date', suffixes=('_etf', '_index'))
            if len(merged) > 60:
                etf_return = merged['close_etf'].iloc[-1] / merged['close_etf'].iloc[-61] - 1
                idx_return = merged['close_index'].iloc[-1] / merged['close_index'].iloc[-61] - 1
                relative_strength = (etf_return - idx_return) * 100

        return {
            'return_1w': _period_return(5),
            'return_1m': _period_return(20),
            'return_3m': _period_return(60),
            'ma20_slope': _ma_slope(20),
            'ma60_slope': _ma_slope(60),
            'volatility_20d': float(volatility) * 100,
            'max_drawdown_6m': float(max_drawdown),
            'avg_volume_20d': float(liquidity_volume),
            'avg_amount_20d': float(liquidity_amount),
            'relative_strength_3m': float(relative_strength)
        }

    def get_all_etf_data(self, benchmark_code: str = 'sh000300') -> Dict:
        """获取ETF综合数据"""
        data = {
            'success': False,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'etfs': [],
            'factors': [],
            'benchmark': {},
            'news': []
        }

        try:
            workday_info = self.get_workday_info()
            data['workday'] = workday_info
            data_date = workday_info.get('last_workday', datetime.now().strftime('%Y-%m-%d'))

            etf_list = self.get_etf_list()
            if not etf_list:
                raise RuntimeError("ETF列表为空")

            benchmark_df = self.get_index_kline(benchmark_code, 'day')
            data['benchmark'] = {'code': benchmark_code, 'data_points': len(benchmark_df)}

            etf_records = []
            factor_records = []
            for etf in etf_list:
                code = etf.get('code')
                name = etf.get('name', '')
                try:
                    kline_df = self.get_kline(code, 'day')
                    if kline_df.empty:
                        continue
                    latest = kline_df.iloc[-1]
                    etf_records.append({
                        'code': code,
                        'name': name,
                        'open': latest.get('open'),
                        'close': latest.get('close'),
                        'high': latest.get('high'),
                        'low': latest.get('low'),
                        'volume': latest.get('volume'),
                        'amount': latest.get('amount'),
                        'data_type': 'day'
                    })

                    factors = self.calculate_factors(kline_df, benchmark_df)
                    factor_records.append({
                        'code': code,
                        'name': name,
                        'factors_json': factors
                    })
                except Exception as e:
                    self.logger.warning(f"处理ETF {code}失败: {e}")

            data['etfs'] = etf_records
            data['factors'] = factor_records

            news_data = self.sector_fetcher._get_financial_news()
            data['news'] = news_data

            if etf_records:
                self.database.save_raw_data(data_date, 'etf_kline', pd.DataFrame(etf_records))
            if factor_records:
                self.database.save_raw_data(data_date, 'etf_factors', pd.DataFrame(factor_records))

            data['success'] = True
            return data

        except Exception as e:
            self.logger.error(f"ETF数据获取失败: {e}")
            data['error'] = str(e)
            return data
