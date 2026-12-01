"""Production dependency composition kept separate from testable orchestration."""

from __future__ import annotations

import asyncio

import aiohttp

from app.application import ApplicationRuntime, ReportPipeline
from app.binance.rest_client import BinanceRestClient
from app.binance.symbol_catalog import SymbolCatalog
from app.binance.ws_client import BinanceWebSocketClient, MarketDataPipeline, split_symbols
from app.config import Settings
from app.health import IngestionHealth
from app.market.bucket_store import BucketStore
from app.market.candidate_history import CandidateHistory
from app.market.selector import CandidateSelector
from app.notification.telegram import TelegramClient
from app.runtime import ShutdownController
from app.scheduling.report_scheduler import ReportScheduler


async def run_live(settings: Settings) -> None:
    """Build all live adapters and keep them inside one graceful lifecycle."""
    health = IngestionHealth()
    shutdown = ShutdownController()
    shutdown.install_signal_handlers(asyncio.get_running_loop())
    async with aiohttp.ClientSession() as session:
        rest = BinanceRestClient(settings.BINANCE_REST_BASE_URL, session=session)
        catalog = SymbolCatalog(
            rest,
            quote_asset=settings.QUOTE_ASSET,
            minimum_quote_volume=settings.MIN_24H_QUOTE_VOLUME,
            excluded_symbols=settings.EXCLUDED_SYMBOLS,
            excluded_base_assets=settings.EXCLUDED_BASE_ASSETS,
        )
        entries = await catalog.refresh()
        if not entries:
            raise RuntimeError("Binance catalog contains no eligible symbols")

        store = BucketStore(
            tuple(entry.symbol for entry in entries),
            max_buckets=settings.WINDOW_SECONDS // settings.BUCKET_SECONDS + 20,
        )
        market = MarketDataPipeline(store, queue_size=settings.QUEUE_MAX_SIZE, health=health)
        selector = CandidateSelector(
            rest,
            minimum_coverage_ratio=settings.MIN_DATA_COVERAGE_RATIO,
            minimum_quote_volume_24h=settings.MIN_24H_QUOTE_VOLUME,
            minimum_quote_volume_5m=settings.MIN_5M_QUOTE_VOLUME,
            minimum_trade_count_5m=settings.MIN_5M_TRADE_COUNT,
            maximum_spread_percent=settings.MAX_SPREAD_PERCENT,
            preliminary_top_n=settings.PRELIMINARY_TOP_N,
            top_n=settings.TOP_N,
        )
        telegram = TelegramClient(
            settings.TELEGRAM_BOT_TOKEN.get_secret_value(),
            settings.TELEGRAM_CHAT_ID,
            session=session,
            health=health,
        )
        pipeline = ReportPipeline(
            catalog=catalog,
            market=market,
            selector=selector,
            notifier=telegram,
            scheduler=ReportScheduler(),
            history=CandidateHistory(),
            window_seconds=settings.WINDOW_SECONDS,
            bucket_seconds=settings.BUCKET_SECONDS,
            short_window_seconds=settings.SHORT_WINDOW_SECONDS,
            timezone=settings.APP_TIMEZONE,
        )
        streams = tuple(
            BinanceWebSocketClient(
                session,
                settings.BINANCE_WS_BASE_URL,
                group,
                market,
                reconnect_base_seconds=settings.RECONNECT_BASE_SECONDS,
                reconnect_max_seconds=settings.RECONNECT_MAX_SECONDS,
                stable_reset_seconds=settings.STABLE_CONNECTION_RESET_SECONDS,
            )
            for group in split_symbols(store.symbols, settings.MAX_STREAMS_PER_CONNECTION)
        )
        runtime = ApplicationRuntime(
            pipeline,
            streams,
            shutdown=shutdown,
            report_interval_seconds=settings.REPORT_INTERVAL_SECONDS,
            report_grace_seconds=settings.REPORT_GRACE_SECONDS,
        )
        await runtime.run()
