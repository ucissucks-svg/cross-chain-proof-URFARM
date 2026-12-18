# UFarm-EVM-Contracts: forged CCIP `onCCIPReceive` via `executeAdapter` — MAINNET VERDICT: WORKS ON MAINNET

- Finding: **#192** — Authorization bypass / contract-enforced role restriction bypass (cross-chain CCIP message forgery via `executeAdapter`)
- Severity: **High** (as classified in the graph; fork PoC proves the contract-enforced router-delivery boundary is bypassed and cross-chain session state + settlement gating are attacker-controlled)
- Scope: `contracts/` of https://github.com/UFarmDigital/UFarm-EVM-Contracts @ **b19a6511**
- Chain: Ethereum mainnet (chain id 1)
- Date: 2026-12-17. Task 19 / intent 8200. Full combined report: `REPORT.md` (this file is the standalone submission copy).

## Verdict

**WORKS ON MAINNET.** Fork PoC against live state (block 26654870) — 5/5 tests pass (tests 2, 3, 5 are the #192 proof).

## Affected deployment (verified on-chain)

- UFarmCore proxy `0xDEF157b807e372a86728F6C28c93fc851A01e4ca` → impl `0xc32dc244B38da84a3fCf7fd2486Ec2dE58077753`
- Vault `0x6B19Ff4C612DAa66Cd29dC2072D922396D924b98` (impl `0x537D75f9f9BFee1F39dCBdf005A20663E892a88e`, curator `0x73730aBf890cB62308F97cc5D1F4803301e0fD5C`)
- Vault adapter gateway module `0x2d2Cf346Fd18eeb86717f4477313cE9721f03c5D`
- Wildcard CrossChainAdapter `0xEc2D0fd251821048DbD1f2d7b3817e6aB16fcC52`
- CCIP router `0x80226fc0Ee2b096224EeAc085Bb9a8cba1146f7D`; crossChainToken = USDC; crossChainFeeToken = LINK

Deployed bytecode matches the local b19a6511 build for all four contracts above except the trailing CBOR metadata hash (`verify_bytecode.py` / `verify_bytecode_output.txt`: `ALL_MATCH_METADATA_ONLY: True`). Source identity: `git archive b19a6511 contracts` diff-clean vs the checkout used for the build.

## Preconditions — live mainnet state evidence (eth_call at block 26654669; `onchain_state.json`)

- `accountingChainId()` = **1**
- `ccipSelectorForChain(42161)` = **4949039107694359620** (only configured chain selector; all other tested ids = 0)
- `crossChainRouter()` = `0x80226fc0...`; `crossChainToken()` = USDC; `crossChainFeeToken()` = LINK; `crossChainGasLimit()` = 600000
- `globalPauseMask()` = 0; `navRequestCooldown()` = 600; `curatorPauseMask(curator)` = 0
- `adapterForVault(keccak256("ufarm.adapter.cross-chain") = 0xbb9449..., vault)` = `0xEc2D...` (wildcard mapping; VaultAdapterUpdated tx `0x2783b582...`, block 25709310)
- vault `crossChainState()` = (state 0 Idle, outboxExists false); `settlementAllowedAt()` = 1797004355; `activeOracleRequestId()` = 0; `isInvalidPrice()` = false; `totalSupply()` = 7101975603592733022
- vault LINK balance = 98767241393741398 (enough for the 0.066814882163439674 LINK CCIP fee); USDC = 2292981
- real role holder: `permissionMask(0x2AB1aB42a102735B79DB03ff5fBBfA4fd63C414D)` = bits 0,1,253 = `VAULT_ASSET_MANAGER | VAULT_SETTLE_MANAGER | MEMBER` (no ADMIN/OWNER)

## Root cause

- `contracts/vault/modules/VaultAdapterGatewayModule.sol:59-75` — `ccipReceive()` is the router-gated entry (`checkNotPaused(CROSS_CHAIN_OPERATIONS_PAUSED)` L61; `msg.sender == core.crossChainRouter()` L63-64) and delegatecalls `ICrossChainAdapter.onCCIPReceive` (L66-68).
- `contracts/vault/modules/VaultAdapterGatewayModule.sol:40-52` — `executeAdapter(adapterId, data)` requires only `MEMBER | VAULT_ASSET_MANAGER` (L43), `checkNotPaused(ADAPTER_EXECUTION_PAUSED)` (L44) and `requireOracleInactive()` (L101), then delegatecalls the same adapter with attacker-controlled calldata.
- `contracts/adapters/CrossChainAdapter.sol:131` — `onCCIPReceive()` has **no caller / doorman check**; it trusts the gateway wrapper for router authentication. It only checks codec decode, `sourceChainSelector == ccipSelectorForChain(expectedSourceChainId)`, `sender == abi.encode(address(this))`, `_isValidLocalDestination`, `_validateDeliveredTokens` — all attacker-controllable calldata.
- `contracts/libraries/CrossChainReducer.sol:7` — `accountingAction()` accepts a `TransferRequest` from any non-accounting `sourceChainId` whose CCIP selector is configured (42161), independent of whether the CCIP router ever delivered it.

## PoC (runnable, fork)

File `proj/foundry/poc/I8200MainnetForkPoC.t.sol`; run from a UFarm-EVM-Contracts checkout at b19a6511 with `foundry/poc/I8200MainnetForkPoC.t.sol` copied in:

```bash
forge test --fork-url https://ethereum-rpc.publicnode.com \
  --match-path foundry/poc/I8200MainnetForkPoC.t.sol -vv
```

Key sequence (`test_2_192_forgedTransferRequest_viaExecuteAdapter`):
1. `vm.prank(0x2AB1...)` (real `MEMBER|VAULT_ASSET_MANAGER`), call `vault.executeAdapter(CROSS_CHAIN_ADAPTER_ID, abi.encodeCall(ICrossChainAdapter.onCCIPReceive, forgedMsg))`.
2. `forgedMsg` = `Any2EVMMessage{sourceChainSelector=4949039107694359620 (42161), sender=abi.encode(vault), data=CrossChainCodec.encode(TransferRequest{version 1, sourceChainId 42161, destinationChainId 1, sessionNonce 1, amount 777e18}), destTokenAmounts=[]}`.
3. Result: state → `AwaitingSatelliteCompletion (3)`, outbox dispatched through live CCIP router (fee 66814882163439674 wei LINK, messageId 0xacd6b21ac1dfbd4ea54221e72f82035d9e54bfce51000825487b3926ecfbe7f6), `settlementAllowedAt = type(uint256).max`.

`test_3_192_forgedTransferSent_phantomDelivery`: a second forged message (TransferSent, destTokenAmounts=[USDC, 777e18]) is accepted → state Idle, `settlementAllowedAt = block.timestamp + 600` (1797568991 @ ts 1797568391), no USDC moved (phantom 777e18 evaluated as delivered).
`test_5_outsider_cannot_executeAdapter`: `permissionMask == 0` account → revert `Unauthorized(address)` (gate exists; attacker model = vault asset manager).

Observed (fork block 26654870):
```
[PASS] test_2_192_forgedTransferRequest_viaExecuteAdapter() (gas: 536542)
  fork block number: 26654870 ; fork block timestamp: 1797568391
  settlementAllowedAt before: 1797004355 ; LINK before: 98767241393741398
  LINK spent on CCIP fee: 66814882163439674 ; state after: 3
[PASS] test_3_192_forgedTransferSent_phantomDelivery() (gas: 632066)
  settlementAllowedAt after phantom delivery: 1797568991
[PASS] test_5_outsider_cannot_executeAdapter() (gas: 79671)
Suite result: ok. 5 passed; 0 failed; 0 skipped
```

## Impact (measured)

- Router-only CCIP delivery boundary bypassed with a real `MEMBER|VAULT_ASSET_MANAGER` account: 1 forged message accepted on first attempt; 0 blocked.
- 1 real CCIP message dispatched from the vault through the live router (messageId 0xacd6...); LINK spent 66814882163439674 wei (balance 98767241393741398 → 31952359230301724).
- `settlementAllowedAt` forced to type(uint256).max → `requireFinanceActive` (VaultGuards.sol:50) makes `settleRequests()` / `onOracleNav()` revert `ORACLE_COOLDOWN_ACTIVE` (settlement freeze until another message/operator action).
- Forged `TransferSent` with phantom `deliveredAmount = 777e18` accepted; session cleared to Idle; settlement re-anchored to attacker-chosen time (now + 600).

## Evidence

`forge_test_output_final.txt` (verbatim), `forge_trace_test2.txt` (trace: executeAdapter → delegatecall gateway 0x2d2Cf... → delegatecall adapter 0xEc2D... → onCCIPReceive; CrossChainOutboxQueued; router ccipSend; CCIPSendRequested messageId 0xacd6...; CrossChainDispatchSucceeded; settlementAllowedAt = 0xffff...; LINK 98767241393741398 → 31952359230301724), `forge_trace_test34.txt`, `onchain_state.json`, `verify_bytecode_output.txt`, `archive_logs_tx.json`.

## Recommended fix

Bind `onCCIPReceive` to the router-delivered path inside the adapter: e.g. require a transient "delivered via ccipReceive" marker set by `VaultAdapterGatewayModule.ccipReceive` (revert in `onCCIPReceive` if absent), or restrict `executeAdapter` to a fixed allowlist of adapter selectors that excludes `onCCIPReceive`. The existing router `msg.sender` check only exists in the wrapper and is defeated by delegatecalling the adapter directly.

## Verdict detail

**WORKS ON MAINNET** — all #192 preconditions verified on live state; fork PoC reproduces the full sequence end-to-end (forged request → dispatch → settlement lock → forged phantom delivery → session clear).
