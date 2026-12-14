"""tailscale-policy の試験。

実行: python3 -m unittest deploy/tailscale/test_tailscale_policy.py
"""

import importlib.machinery
import importlib.util
import pathlib
import subprocess
import unittest

SCRIPT = pathlib.Path(__file__).with_name("tailscale-policy")
_loader = importlib.machinery.SourceFileLoader("tailscale_policy", str(SCRIPT))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
policy = importlib.util.module_from_spec(_spec)
_loader.exec_module(policy)

KEYCHAIN_ATTRS = """keychain: "/Users/u/Library/Keychains/login.keychain-db"
class: "genp"
attributes:
    "acct"<blob>="kXyZ123CNTRL"
    "svce"<blob>="pda-tailscale-oauth"
"""


def fake_security(attrs_stdout=KEYCHAIN_ATTRS, secret="tskey-client-secret", code=0):
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        if "-w" in args:
            return subprocess.CompletedProcess(args, code, stdout=secret + "\n", stderr="")
        return subprocess.CompletedProcess(args, code, stdout=attrs_stdout, stderr="")

    return run, calls


class ReadCredentialsTest(unittest.TestCase):
    def test_env_takes_precedence_over_keychain(self):
        run, calls = fake_security()
        creds = policy.read_credentials({"TS_OAUTH_ID": "id", "TS_OAUTH_SECRET": "s"}, run=run)
        self.assertEqual(creds, ("id", "s"))
        self.assertEqual(calls, [])

    def test_reads_account_and_secret_from_keychain(self):
        run, calls = fake_security()
        creds = policy.read_credentials({}, run=run)
        self.assertEqual(creds, ("kXyZ123CNTRL", "tskey-client-secret"))
        self.assertTrue(all(policy.KEYCHAIN_SERVICE in c for c in calls))

    def test_missing_keychain_item_explains_how_to_register(self):
        run, _ = fake_security(attrs_stdout="", code=44)
        with self.assertRaises(SystemExit) as ctx:
            policy.read_credentials({}, run=run)
        self.assertIn("add-generic-password", str(ctx.exception))


class PusherTest(unittest.TestCase):
    def test_command_passes_absolute_policy_file(self):
        cmd, _ = policy.pusher_invocation("apply", pathlib.Path("deploy/tailscale/policy.hujson"), pathlib.Path("/c/version-cache.json"))
        self.assertEqual(cmd[-1], "apply")
        self.assertIn(f"--policy-file={pathlib.Path('deploy/tailscale/policy.hujson').resolve()}", cmd)
        self.assertIn("--github-syntax=false", cmd)

    def test_runs_in_cache_directory(self):
        # gitops-pusher は --cache-file を解釈する前に ./version-cache.json を開くので、置き場は作業ディレクトリで決まる
        _, cwd = policy.pusher_invocation("test", pathlib.Path("/p/policy.hujson"), pathlib.Path("/c/version-cache.json"))
        self.assertEqual(cwd, pathlib.Path("/c"))
        self.assertEqual(policy.CACHE_FILE.name, "version-cache.json")

    def test_env_carries_oauth_client_and_default_tailnet(self):
        env = policy.pusher_env({"PATH": "/bin", "TS_API_KEY": "old"}, ("id", "s"))
        self.assertEqual(env["TS_OAUTH_ID"], "id")
        self.assertEqual(env["TS_OAUTH_SECRET"], "s")
        self.assertEqual(env["TS_TAILNET"], "-")
        self.assertNotIn("TS_API_KEY", env)
        self.assertEqual(env["PATH"], "/bin")


if __name__ == "__main__":
    unittest.main()
