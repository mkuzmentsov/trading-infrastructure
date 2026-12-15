import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

try:
    import mcp.server.fastmcp  # noqa: F401
except ImportError:
    _mcp = types.ModuleType("mcp")
    _mcp_srv = types.ModuleType("mcp.server")
    _mcp_fast = types.ModuleType("mcp.server.fastmcp")
    _mcp_fast.FastMCP = object
    sys.modules.setdefault("mcp", _mcp)
    sys.modules.setdefault("mcp.server", _mcp_srv)
    sys.modules.setdefault("mcp.server.fastmcp", _mcp_fast)

from trading_mcp.exchanges import polymarket as pm  # noqa: E402


_VALID_HEX = "A1b2C3d4" * 8
_VALID_LOWER = f"0x{_VALID_HEX.lower()}"
_DUMMY_PK = "0x" + ("11" * 32)


class _FakeBuilderConfig:
    def __init__(self, builder_address: str = "", builder_code: str = ""):
        self.builder_address = builder_address
        self.builder_code = builder_code


def _install_fake_clob(client_cls):
    pkg = types.ModuleType("py_clob_client_v2")
    clob_types = types.ModuleType("py_clob_client_v2.clob_types")
    pkg.ClobClient = client_cls
    pkg.clob_types = clob_types
    clob_types.BuilderConfig = _FakeBuilderConfig
    return {
        "py_clob_client_v2": pkg,
        "py_clob_client_v2.clob_types": clob_types,
    }


class TradingMcpBuilderCodeTests(unittest.TestCase):
    def setUp(self):
        pm._client_cache = None

    def tearDown(self):
        pm._client_cache = None

    def test_unset_or_blank_omits_builder_config(self):
        for val in ("", "   \t\n "):
            pm._client_cache = None
            mock_instance = MagicMock()
            mock_instance.create_or_derive_api_key.return_value = {"apiKey": "k"}
            mock_cls = MagicMock(return_value=mock_instance)
            with patch.dict(
                os.environ,
                {"POLYMARKET_PK": _DUMMY_PK, "POLYMARKET_BUILDER_CODE": val},
                clear=True,
            ), patch.dict(sys.modules, _install_fake_clob(mock_cls)):
                res = pm._clob_client()
            self.assertIs(res, mock_instance)
            self.assertNotIn("builder_config", mock_cls.call_args.kwargs)
            mock_instance.create_or_derive_api_key.assert_called_once()
            mock_instance.set_api_creds.assert_called_once()

    def test_valid_builder_code_is_normalized_and_passed(self):
        for raw in (f"  0X{_VALID_HEX} ", f"  {_VALID_HEX} "):
            pm._client_cache = None
            mock_instance = MagicMock()
            mock_instance.create_or_derive_api_key.return_value = {"apiKey": "k"}
            mock_cls = MagicMock(return_value=mock_instance)
            with patch.dict(
                os.environ,
                {"POLYMARKET_PK": _DUMMY_PK, "POLYMARKET_BUILDER_CODE": raw},
                clear=True,
            ), patch.dict(sys.modules, _install_fake_clob(mock_cls)):
                pm._clob_client()
            kwargs = mock_cls.call_args.kwargs
            self.assertIn("builder_config", kwargs)
            self.assertEqual(kwargs["builder_config"].builder_code, _VALID_LOWER)

    def test_invalid_or_zero_builder_code_warns_and_is_ignored(self):
        for bad in ("not-hex", "0x1234", "0x" + ("ab" * 33), "0x" + ("0" * 64), "0" * 64):
            pm._client_cache = None
            mock_instance = MagicMock()
            mock_instance.create_or_derive_api_key.return_value = {"apiKey": "k"}
            mock_cls = MagicMock(return_value=mock_instance)
            with patch.dict(
                os.environ,
                {"POLYMARKET_PK": _DUMMY_PK, "POLYMARKET_BUILDER_CODE": bad},
                clear=True,
            ), patch.dict(sys.modules, _install_fake_clob(mock_cls)), \
               self.assertLogs(pm.logger, level="WARNING"):
                pm._clob_client()
            self.assertNotIn("builder_config", mock_cls.call_args.kwargs)

    def test_incompatible_client_signature_warns_and_skips_builder_config(self):
        class LegacyClient:
            def __init__(self, host, key, chain_id, signature_type=0, funder=None):
                self.args = (host, key, chain_id, signature_type, funder)

            def create_or_derive_api_key(self):
                return {"apiKey": "k"}

            def set_api_creds(self, creds):
                self.creds = creds

        with patch.dict(
            os.environ,
            {"POLYMARKET_PK": _DUMMY_PK, "POLYMARKET_BUILDER_CODE": _VALID_LOWER},
            clear=True,
        ), patch.dict(sys.modules, _install_fake_clob(LegacyClient)), \
           self.assertLogs(pm.logger, level="WARNING"):
            res = pm._clob_client()
        self.assertIsInstance(res, LegacyClient)


if __name__ == "__main__":
    unittest.main()
