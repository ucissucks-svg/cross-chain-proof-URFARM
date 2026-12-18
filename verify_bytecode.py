#!/usr/bin/env python3
"""Compare deployed mainnet runtime bytecode against local b19a6511 build artifacts.

Patching immutables: the artifacts' immutable slots are filled with the deployed
contract's own address (same convention used for the i8180 lifecycle-module check).
We report diff positions and whether all diffs fall in the last 256 bytes (CBOR metadata).
"""
import json
import requests

RPC = "https://ethereum-rpc.publicnode.com"
S = requests.Session()
OUT = "/home/kali/ARTEX/data/tasks/19/i8181/UFarm-EVM-Contracts/out-foundry"

TARGETS = [
    ("CrossChainAdapter (wildcard, 0xEc2D...)", "0xEc2D0fd251821048DbD1f2d7b3817e6aB16fcC52",
     f"{OUT}/CrossChainAdapter.sol/CrossChainAdapter.json"),
    ("VaultAdapterGatewayModule (vault module, 0x2d2C...)", "0x2d2Cf346Fd18eeb86717f4477313cE9721f03c5D",
     f"{OUT}/VaultAdapterGatewayModule.sol/VaultAdapterGatewayModule.json"),
    ("UFarmCore impl (0xc32d...)", "0xc32dc244b38da84a3fcf7fd2486ec2de58077753",
     f"{OUT}/UFarmCore.sol/UFarmCore.json"),
    ("UFarmVault impl (0x537D...)", "0x537D75f9f9BFee1F39dCBdf005A20663E892a88e",
     f"{OUT}/UFarmVault.sol/UFarmVault.json"),
]


def get_code(addr):
    r = S.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": "eth_getCode",
                          "params": [addr, "latest"]}, timeout=25).json()
    if "result" not in r:
        raise RuntimeError(r)
    return r["result"][2:].lower()


def load_artifact(path):
    a = json.load(open(path))
    db = a["deployedBytecode"]["object"].lower()
    if db.startswith("0x"):
        db = db[2:]
    return a, db


def patch(db, art, addr):
    b = bytearray(bytes.fromhex(db))
    refs = art["deployedBytecode"].get("immutableReferences", {})
    for _id, lst in refs.items():
        for ref in lst:
            s, ln = ref["start"], ref["length"]
            v = bytes.fromhex("00" * (ln - 20)) + bytes.fromhex(addr[2:].lower())
            b[s:s + ln] = v
    return b.hex()


def main():
    ok_all = True
    for name, addr, artpath in TARGETS:
        code = get_code(addr)
        art, db = load_artifact(artpath)
        patched = patch(db, art, addr)
        n = min(len(code), len(patched))
        diffs = [i for i in range(0, n, 2) if code[i:i + 2] != patched[i:i + 2]]
        metadata_only = all(d // 2 >= len(code) // 2 - 256 for d in diffs) and len(code) == len(patched)
        print(f"== {name}")
        print(f"   addr {addr} code_len {len(code)//2} artifact_len {len(db)//2}")
        print(f"   diff_bytes {len(diffs)} metadata_only {metadata_only}")
        if diffs:
            print(f"   first10 {diffs[:10]} last10 {diffs[-10:]}")
        if metadata_only:
            print(f"   chain_tail  0x{code[-256:]}")
            print(f"   artifact_tail 0x{patched[-256:]}")
        else:
            ok_all = False
    print("ALL_MATCH_METADATA_ONLY:", ok_all)


if __name__ == "__main__":
    main()
