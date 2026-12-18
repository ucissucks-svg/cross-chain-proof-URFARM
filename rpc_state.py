#!/usr/bin/env python3
"""On-chain state snapshot for the UFarm mainnet fork verification (intent 8200).

Reads the live Ethereum-mainnet UFarm deployment state with eth_call only.
Saves the snapshot to onchain_state.json in this work dir.
"""
import json
import time
import requests

S = requests.Session()

RPCS = [
    "https://ethereum-rpc.publicnode.com",
    "https://cloudflare-eth.com",
    "https://eth.drpc.org",
]

CORE = "0xDEF157b807e372a86728F6C28c93fc851A01e4ca"
CROSS_CHAIN_ID = "0xbb944973a96662d813f257218489b801244388f73c2250ff205f5d3771b8cb9b"
USDC = "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
LINK = "0x514910771af9ca656af840dff83e8264ecf986ca"

# vaults from prior discovery (i8184 vault_states.json)
VAULTS = [
    "0x0e2bab1cbe0182b2b7d61244ff3815b2962dce26",
    "0x2a6ff700dd98002aea64cb2c07588e3fd025b852",
    "0x406a69a47575ccf29444b7ff84d0189decbaa924",
    "0x4bfebf70ee021348a32b75270979bb0759ad626f",
    "0x57e9df3ace55ad3759c9809b037eb987b843c072",
    "0x5d5ef95f6cf3b405466420aeffdc07cde4c88529",
    "0x6b19ff4c612daa66cd29dc2072d922396d924b98",
    "0x758a0f7cd23785c6e6c19540e35138d6c09853e9",
    "0x820b7a4479a7590b8f88b686ef4408228963522c",
    "0x8cda6720d5dc56a3da158cb735595d65d98f9ed9",
    "0x8d5348469858b9d0a63f90aaa39cf94ec0fa1571",
    "0x9c6b9c54ae0d582f09d0c2e393bc962a2b4c795e",
    "0xa2c1f77f524ee53fce6b30c1f853b2039563c832",
    "0xba1f4714fce392f060ea26fbd89be19edf9bb467",
    "0xbac6712ed41296158e7a4410bcffae91cd4cd0de",
    "0xbebb9d787504e6298bcc56871aab139bc0fec44f",
    "0xc490e43181043bae006d3fde42c71ed2cb675628",
    "0xd1c832c2d565d00243ec36b2fb8afd0889d59335",
    "0xe2ad6670cc26f68d14846e17ae3d3f220ed2b3db",
    "0xe84f0b7cbfe70fa6faefeaff0c340a6ba2a60525",
    "0xebb9fdadd7fd5ba1f447a0c97779654900806734",
    "0xf83cdbbc37d58fd383cf50a1a513be211b6fb158",
]

# (vault, account) holders known from i8184 discovery
HOLDERS = [
    ("0x0e2bab1cbe0182b2b7d61244ff3815b2962dce26", "0xfd98422fa15ffda7513f9d17bed099ffb74ce0a0"),
    ("0xebb9fdadd7fd5ba1f447a0c97779654900806734", "0xb920e45b939707d803272971021bd23404adcd23"),
    ("0x820b7a4479a7590b8f88b686ef4408228963522c", "0xb920e45b939707d803272971021bd23404adcd23"),
    ("0xe84f0b7cbfe70fa6faefeaff0c340a6ba2a60525", "0x48fefeaac70a26ab796c198d01460af79f0e75f8"),
    ("0x8d5348469858b9d0a63f90aaa39cf94ec0fa1571", "0x9885edcdf6c16369e6017de506fd9a563bf93217"),
    ("0xf83cdbbc37d58fd383cf50a1a513be211b6fb158", "0x59bd6877f98e5de1ae48258a87a13e2a9473eb43"),
    ("0xf83cdbbc37d58fd383cf50a1a513be211b6fb158", "0x2ab1ab42a102735b79db03ff5fbbfa4fd63c414d"),
    ("0xf83cdbbc37d58fd383cf50a1a513be211b6fb158", "0xfd98422fa15ffda7513f9d17bed099ffb74ce0a0"),
    ("0x5d5ef95f6cf3b405466420aeffdc07cde4c88529", "0x48fefeaac70a26ab796c198d01460af79f0e75f8"),
    ("0x6b19ff4c612daa66cd29dc2072d922396d924b98", "0x2ab1ab42a102735b79db03ff5fbbfa4fd63c414d"),
    ("0x6b19ff4c612daa66cd29dc2072d922396d924b98", "0xfd98422fa15ffda7513f9d17bed099ffb74ce0a0"),
    ("0x4bfebf70ee021348a32b75270979bb0759ad626f", "0xb920e45b939707d803272971021bd23404adcd23"),
    ("0xbebb9d787504e6298bcc56871aab139bc0fec44f", "0x2ab1ab42a102735b79db03ff5fbbfa4fd63c414d"),
    ("0xbebb9d787504e6298bcc56871aab139bc0fec44f", "0xfd98422fa15ffda7513f9d17bed099ffb74ce0a0"),
    ("0xbac6712ed41296158e7a4410bcffae91cd4cd0de", "0x2ab1ab42a102735b79db03ff5fbbfa4fd63c414d"),
    ("0xd1c832c2d565d00243ec36b2fb8afd0889d59335", "0xe53a646a7aef9a2247f22cb9fe7fafba34a7b954"),
    ("0xc490e43181043bae006d3fde42c71ed2cb675628", "0x2ab1ab42a102735b79db03ff5fbbfa4fd63c414d"),
    ("0xc490e43181043bae006d3fde42c71ed2cb675628", "0xfd98422fa15ffda7513f9d17bed099ffb74ce0a0"),
    ("0xe2ad6670cc26f68d14846e17ae3d3f220ed2b3db", "0x2b0b23e02abbebffb6de7105d5ba5a0cc09fcdd7"),
    ("0x406a69a47575ccf29444b7ff84d0189decbaa924", "0xe53a646a7aef9a2247f22cb9fe7fafba34a7b954"),
    ("0x406a69a47575ccf29444b7ff84d0189decbaa924", "0xfd98422fa15ffda7513f9d17bed099ffb74ce0a0"),
    ("0x57e9df3ace55ad3759c9809b037eb987b843c072", "0xe53a646a7aef9a2247f22cb9fe7fafba34a7b954"),
    ("0x57e9df3ace55ad3759c9809b037eb987b843c072", "0xfd98422fa15ffda7513f9d17bed099ffb74ce0a0"),
    ("0xa2c1f77f524ee53fce6b30c1f853b2039563c832", "0xea5a0514cc0b7ad227ac77bd86a68774696b5ca8"),
    ("0x2a6ff700dd98002aea64cb2c07588e3fd025b852", "0xe53a646a7aef9a2247f22cb9fe7fafba34a7b954"),
    ("0x2a6ff700dd98002aea64cb2c07588e3fd025b852", "0xfd98422fa15ffda7513f9d17bed099ffb74ce0a0"),
    ("0x758a0f7cd23785c6e6c19540e35138d6c09853e9", "0x48fefeaac70a26ab796c198d01460af79f0e75f8"),
    ("0xba1f4714fce392f060ea26fbd89be19edf9bb467", "0x48fefeaac70a26ab796c198d01460af79f0e75f8"),
    ("0x8cda6720d5dc56a3da158cb735595d65d98f9ed9", "0x5226801878c72dc859865d3297c99483e4a9d885"),
    ("0x9c6b9c54ae0d582f09d0c2e393bc962a2b4c795e", "0xc2a27897f7721f3a8ef14c5b8fee0cdf5acce5c2"),
]

SEL = {
    "accountingChainId()": "0x6bc05212",
    "crossChainRouter()": "0x48db3509",
    "crossChainToken()": "0x78170234",
    "crossChainFeeToken()": "0x680e2fa3",
    "crossChainGasLimit()": "0x0a9be414",
    "globalPauseMask()": "0x1792fe2b",
    "ccipSelectorForChain(uint64)": "0x1594baf8",
    "adapterForVault(bytes32,address)": "0x4086e74d",
    "navRequestCooldown()": "0xc14111ba",
    "crossChainState()": "0x5082fa3f",
    "settlementAllowedAt()": "0x12b4f829",
    "activeOracleRequestId()": "0x5a2629ce",
    "permissionMask(address)": "0xc6b58559",
    "curatorPauseMask(address)": "0x5ef41933",
    "accountHasPermission(address,uint256)": "0x6dc76368",
    "curator()": "0xe66f53b7",
    "asset()": "0x38d52e0f",
    "totalSupply()": "0x18160ddd",
    "balanceOf(address)": "0x70a08231",
    "isInvalidPrice()": "0x2a21e2e7",
}


def rpc(method, params, rpcs=None, retries=3):
    rpcs = rpcs or RPCS
    last = None
    for url in rpcs:
        for _ in range(retries):
            try:
                r = S.post(url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, timeout=25)
                j = r.json()
                if "result" in j:
                    return j["result"]
                last = j
            except Exception as e:
                last = str(e)
            time.sleep(0.4)
    raise RuntimeError(f"rpc failed {method}: {last}")


def call(to, data):
    return rpc("eth_call", [{"to": to, "data": data}, "latest"])


def word(hexstr, i=0):
    h = hexstr[2:] if hexstr.startswith("0x") else hexstr
    return "0x" + h[i * 64:(i + 1) * 64]


def to_addr(w):
    return "0x" + w[-40:]


def to_int(w):
    return int(w, 16)


def main():
    out = {}
    bn = int(rpc("eth_blockNumber", []), 16)
    out["blockNumber"] = bn
    out["timestamp"] = int(rpc("eth_getBlockByNumber", [hex(bn), False])["timestamp"], 16)

    core = {}
    core["accountingChainId"] = to_int(call(CORE, SEL["accountingChainId()"]))
    core["crossChainRouter"] = to_addr(call(CORE, SEL["crossChainRouter()"]))
    core["crossChainToken"] = to_addr(call(CORE, SEL["crossChainToken()"]))
    core["crossChainFeeToken"] = to_addr(call(CORE, SEL["crossChainFeeToken()"]))
    core["crossChainGasLimit"] = to_int(call(CORE, SEL["crossChainGasLimit()"]))
    core["globalPauseMask"] = to_int(call(CORE, SEL["globalPauseMask()"]))
    core["navRequestCooldown"] = to_int(call(CORE, SEL["navRequestCooldown()"]))

    sels = {}
    for cid in [1, 10, 56, 137, 43114, 8453, 59144, 534352, 42220, 1284, 250, 100, 11155111, 421614]:
        data = SEL["ccipSelectorForChain(uint64)"] + hex(cid)[2:].rjust(64, "0")
        sels[str(cid)] = to_int(call(CORE, data))
    # 42161 explicit too
    data = SEL["ccipSelectorForChain(uint64)"] + hex(42161)[2:].rjust(64, "0")
    sels["42161"] = to_int(call(CORE, data))
    out["core"] = core
    out["ccipSelectors"] = sels
    print("block", bn, "ts", out["timestamp"])
    print("core", json.dumps(core))
    print("selectors", json.dumps(sels))

    # vaults
    vaults = {}
    for v in VAULTS:
        vd = {}
        vd["curator"] = to_addr(call(v, SEL["curator()"]))
        vd["asset"] = to_addr(call(v, SEL["asset()"]))
        vd["totalSupply"] = to_int(call(v, SEL["totalSupply()"]))
        vd["settlementAllowedAt"] = to_int(call(v, SEL["settlementAllowedAt()"]))
        vd["activeOracleRequestId"] = to_int(call(v, SEL["activeOracleRequestId()"]))
        try:
            vd["isInvalidPrice"] = to_int(call(v, SEL["isInvalidPrice()"])) != 0
        except Exception:
            vd["isInvalidPrice"] = None
        cc = call(v, SEL["crossChainState()"])
        h = cc[2:]
        vd["ccState"] = int(h[0:64], 16) if len(h) >= 64 else None
        vd["ccOutboxExists"] = int(h[64:128], 16) if len(h) >= 128 else None
        # adapter resolution with cross-chain adapter id
        ad = SEL["adapterForVault(bytes32,address)"] + CROSS_CHAIN_ID[2:] + v[2:].rjust(64, "0")
        vd["crossChainAdapter"] = to_addr(call(CORE, ad))
        # LINK / USDC balances
        bal = "0x70a08231" + v[2:].rjust(64, "0")
        vd["linkBal"] = to_int(call(LINK, bal))
        vd["usdcBal"] = to_int(call(USDC, bal))
        vaults[v] = vd
        print(v, "cur", vd["curator"][:10], "sAA", vd["settlementAllowedAt"], "req", vd["activeOracleRequestId"],
              "cc", vd["ccState"], vd["ccOutboxExists"], "adapter", vd["crossChainAdapter"][:10],
              "link", vd["linkBal"], "usdc", vd["usdcBal"], "pause", call(CORE, SEL["curatorPauseMask(address)"] + v[2:].rjust(64,"0"))[-4:])
    out["vaults"] = vaults

    # holders
    holders = {}
    for v, a in HOLDERS:
        data = SEL["permissionMask(address)"] + a[2:].rjust(64, "0")
        m = to_int(call(v, data))
        holders.setdefault(v, {})[a] = m
    out["holders"] = holders

    with open("/home/kali/ARTEX/data/tasks/19/i8200/onchain_state.json", "w") as f:
        json.dump(out, f, indent=1)
    print("saved onchain_state.json")


if __name__ == "__main__":
    main()
