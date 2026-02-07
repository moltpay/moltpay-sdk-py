# moltpay-sdk-py

> Production-ready Python SDK for MoltPay Protocol - AI Agent Banking Infrastructure

[![PyPI version](https://badge.fury.io/py/moltpay-sdk.svg)](https://badge.fury.io/py/moltpay-sdk)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Tests](https://img.shields.io/badge/tests-60%20brightgreen?logo=pytest)](https://github.com/moltpay/moltpay-sdk-py/actions)

## Overview

`moltpay-sdk-py` is the official **production-ready** Python SDK for MoltPay protocol - an AI-Agent Bank for autonomous financial operations. Built with async-first architecture, type safety, and production-grade resilience features.

**Perfect for:**
- AI agents that need autonomous banking capabilities
- Multi-chain payment operations (Ethereum, Solana, EVM)
- Applications requiring policy-driven financial controls
- Systems needing high-reliability transaction processing

## Features

### Core Capabilities
- ✅ **Agent Account Management** - Create and manage AI agent bank accounts
- ✅ **Multi-Chain Support** - Ethereum, Solana, and EVM-compatible chains
- ✅ **Policy Enforcement** - Built-in validation for spending limits and recipient controls
- ✅ **Payment Streaming** - Continuous payment streams with configurable intervals
- ✅ **Batch Payments** - Concurrent payment processing with automatic retry
- ✅ **Decimal Precision** - All financial calculations use `Decimal` (no float precision loss)

### Production-Grade Features (NEW in v0.2.0)
- 🛡️ **Circuit Breaker** - Prevents cascading failures during API outages
- 🔄 **Exponential Backoff Retry** - Automatic retry with jitter for transient failures
- ⚡ **Rate Limiting** - Token bucket rate limiter for API request management
- 🔐 **Request Signing** - HMAC-SHA256 signature support for secure API communication
- 🧹 **Resource Cleanup** - Async context managers for proper resource management
- 📊 **Health Monitoring** - Built-in health status checking

## Installation

```bash
# Basic installation
pip install moltpay-sdk

# With Solana support
pip install moltpay-sdk[solana]

# Development
pip install moltpay-sdk[dev]
```

## Quick Start

```python
import asyncio
from moltpay_sdk import MoltPaySDK, SDKConfig, Network, Currency, PaymentRequest

async def main():
    # Initialize SDK with production-ready features
    config = SDKConfig(
        network=Network.TESTNET,
        api_url="https://api.testnet.moltpay.app",
        api_key="your-api-key",          # Optional: for authentication
        api_secret="your-api-secret",   # Optional: for request signing
        max_retries=3,                   # Retry failed requests
        circuit_breaker_threshold=5,    # Open circuit after N failures
        rate_limit_capacity=10,         # Max 10 requests per second
    )

    # Use as async context manager for automatic cleanup
    async with MoltPaySDK(config) as sdk:
        # Create agent account
        account = await sdk.create_agent_account(
            agent_id="agent-123",
            policy_config={
                "per_transaction_limit": "100",
                "allowed_recipients": ["agent-456"],
            },
        )

        # Send payment with automatic retry and circuit breaker protection
        payment = await account.send_payment(
            PaymentRequest(
                recipient="agent-456",
                amount="50",
                currency=Currency.MPAY,
            )
        )
        print(f"Payment sent: {payment.transaction_hash}")

asyncio.run(main())
```

## API Reference

### SDK Configuration Options

```python
from moltpay_sdk import SDKConfig, Network

config = SDKConfig(
    network=Network.TESTNET,           # Network: mainnet, testnet, local
    rpc_urls={                        # Optional: direct blockchain RPC URLs
        "ethereum": "https://eth.llamarpc.com",
        "solana": "https://api.mainnet-beta.solana.com",
    },
    api_url="https://api.moltpay.app",  # MoltPay API (recommended)
    api_key="your-key",                 # API key for authentication
    api_secret="your-secret",           # Secret for request signing
    timeout=30,                         # Request timeout (seconds)
    max_retries=3,                      # Maximum retry attempts
    circuit_breaker_threshold=5,       # Circuit breaker failure threshold
    rate_limit_capacity=10,            # Rate limit burst capacity
    rate_limit_refill_rate=1.0,        # Rate limit tokens per second
    log_level="INFO",                    # Logging level
)
```

### Circuit Breaker & Rate Limiting

```python
# Check SDK health status
async with MoltPaySDK(config) as sdk:
    health = sdk.get_health_status()
    print(f"Circuit breaker: {health['circuit_breaker']['state']}")
    print(f"Available rate tokens: {health['rate_limiter']['available_tokens']}")
```

### Retry Logic

```python
from moltpay_sdk import with_retry

@with_retry(max_retries=5, initial_delay=1.0)
async def my_operation():
    # This will be automatically retried on failure
    await risky_api_call()
```

### Payment Streaming

```python
from moltpay_sdk import StreamManager, Currency

stream_manager = sdk.get_stream_manager()

# Create payment stream: 1000 MPAY over 60 seconds, 1 second intervals
stream = await stream_manager.create_stream(
    from_agent="agent-123",
    to_agent="agent-456",
    amount="1000",
    currency=Currency.MPAY,
    duration=60,
    interval=1,
)

# Cancel stream anytime
await stream.cancel()
```

### Batch Payments with Retry

```python
from moltpay_sdk import BatchPayment, PaymentRequest

batch = BatchPayment(account)

payments = [
    PaymentRequest(recipient="agent-1", amount="10", currency=Currency.MPAY),
    PaymentRequest(recipient="agent-2", amount="20", currency=Currency.MPAY),
]

result = await batch.send_batch_with_retry(payments, max_retries=3)
print(f"Success: {result['success']}, Failed: {result['failed']}")
```

## Examples

See the [`examples/`](examples/) directory for complete examples:

- **Basic Usage**: Simple SDK usage with accounts and payments
- **Streaming**: Payment streaming with real-time control
- **Batch Payments**: Concurrent payment processing

Run examples:
```bash
python examples/basic_usage.py
python examples/streaming.py
python examples/batch_payments.py
```

## Development

### Setup Development Environment

```bash
# Clone repository
git clone https://github.com/moltpay/moltpay-sdk-py.git
cd moltpay-sdk-py

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -e ".[dev]"

# Run tests (71% coverage)
pytest

# Format code
black src tests

# Lint
ruff check src tests

# Type check
mypy src
```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage report
pytest --cov=src/moltpay_sdk --cov-report=html

# Run specific test file
pytest tests/test_api.py -v
```

## Changelog

### [0.2.0] - 2025-02-07

#### Production-Ready Release 🚀

**Critical Fixes**
- Fixed float to `Decimal` conversion for all financial calculations (eliminates precision loss)
- Added proper input validation with maximum 18 decimal places check

**New Production Features**
- **Circuit Breaker Pattern**: Prevents cascading failures during API outages
- **Exponential Backoff Retry**: Automatic retry with jitter for transient failures
- **Rate Limiting**: Token bucket rate limiter for API request management
- **Request Signing**: HMAC-SHA256 signature support for secure API communication
- **Async Context Managers**: Proper resource cleanup with `async with` support
- **Health Monitoring**: Built-in health status checking

**Improvements**
- Better error messages with detailed context
- Connection pooling for HTTP clients
- Type safety improvements with proper forward references
- Enhanced logging configuration

**Tests**
- 60 comprehensive tests with 71% code coverage
- Tests for circuit breaker, rate limiter, and retry logic
- Mock-based tests for external dependencies

---

### [0.1.0] - 2024-02-04

#### Initial Release

**Core Features**
- MoltPaySDK main SDK class
- AgentAccount management
- Multi-chain support (Ethereum, Solana)
- Policy enforcement
- Payment streaming
- Batch payments
- API client with fallback support

## Requirements

- Python 3.10+
- Async support (asyncio)
- httpx for HTTP clients
- web3.py for blockchain interaction
- Pydantic for type validation

## License

MIT License - see [LICENSE](./LICENSE) for details.

## Links

- **Documentation**: https://docs.moltpay.app/python-sdk
- **GitHub**: https://github.com/moltpay/moltpay-sdk-py
- **Issues**: https://github.com/moltpay/moltpay-sdk-py/issues
- **MoltPay**: https://moltpay.app
