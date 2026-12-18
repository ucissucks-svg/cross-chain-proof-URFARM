# UFarm-EVM-Contracts: `CROSS_CHAIN_OPERATIONS_PAUSED` bypass via `executeAdapter` → `onCCIPReceive` — MAINNET VERDICT: WORKS ON MAINNET (pause precondition reproduced in-test)

- Finding: **#197** — Contract-enforced pause bypass (`PauseMask.CROSS_CHAIN_OPERATIONS_PAUSED`) via executeAdapter → CrossChainAdapter.onCCIPReceive
- Severity: **Medium** (as classified in the graph)
- Scope: `contracts/` of https://github.com/UFarmDigital/UFarm-EVM-Contracts @ **b19a6511**
- Chain: Ethereum mainnet (chain id 1)
- Date: 2026-12-17. Task 19 / intent 8200. Full combined report: `REPORT.md` (this file is the standalone submission copy).

## Verdict

**WORKS ON MAINNET** under the finding's own precondition (the operator's emergency pause, `globalPauseMask` bit 1<<8). The live `globalPauseMask()` is 0 at block 26654669 (verified); the fork test reproduces the precondition with the real permissioned setter and then demonstrates the bypass.

## Affected deployment (verified on-chain)

- UFarmCore proxy `0xDEF157b807e372a86728F6C28c93fc851A01e4ca` → impl `0xc32dc244B38da84a3fCf7fd2486Ec2dE58077753`
- Vault `0x6B19Ff4C612DAa66Cd29dC2072D922396D924b98` (impl `0x537D75f9...`, curator `0x73730aBf...`)
- Vault adapter gateway module `0x2d2Cf346Fd18eeb86717f4477313cE9721f03c5D`
- Wildcard CrossChainAdapter `0xEc2D0fd251821048DbD1f2d7b3817e6aB16fcC52`
- CCIP router `0x80226fc0Ee2b096224EeAc085Bb9a8cba1146f7D`; crossChainToken = USDC; crossChainFeeToken = LINK

Deployed bytecode matches the local b19a6511 build for all four contracts except the trailing CBOR metadata hash (`verify_bytecode_output.txt`: `ALL_MATCH_METADATA_ONLY: True`).

## Preconditions — live mainnet state evidence (eth_call at block 26654669; `onchain_state.json`)

- `accountingChainId()` = 1; `ccipSelectorForChain(42161)` = 4949039107694359620 (only configured selector)
- `globalPauseMask()` = **0** (the pause state is the finding's precondition; set in-run by the real pause manager)
- `curatorPauseMask(0x73730aBf...)` = 0
- vault `crossChainState()` = (0 Idle, outboxExists false); `activeOracleRequestId()` = 0; `settlementAllowedAt()` = 1797004355; LINK balance = 98767241393741398
- real role holder for executeAdapter: `permissionMask(0x2AB1aB42a102735B79DB03ff5fBBfA4fd63C414D)` bits 0,1,253 = `VAULT_ASSET_MANAGER | VAULT_SETTLE_MANAGER | MEMBER` (no ADMIN/OWNER)
- real pause manager: `0xA37060f68ffb503172827Eb7b925a7611165A007`; `accountHasPermission(0xA370..., MEMBER | CORE_PAUSE_MANAGER)` = **true** (core PermissionUpdated tx `0x71728ed9...`, block 25716563; a second holder `0xaa14D7C91935381CAD2c5eCe1e0E01b7AAdd7F77` tx `0x4348817a...`, block 25717565)

## Root cause

- `contracts/vault/modules/VaultAdapterGatewayModule.sol:61` — the router-gated `ccipReceive()` enforces `VaultGuards.checkNotPaused(PauseMask.CROSS_CHAIN_OPERATIONS_PAUSED)`.
- `contracts/vault/modules/VaultAdapterGatewayModule.sol:44` — `executeAdapter()` enforces only `VaultGuards.checkNotPaused(PauseMask.ADAPTER_EXECUTION_PAUSED)` (bit 1<<7); this passes while bit 1<<8 is set.
- `contracts/adapters/CrossChainAdapter.sol:131` — `onCCIPReceive()` has **no pause check**, while all four outbound entries call `_checkCrossChainNotPaused` (`CrossChainAdapter.sol:60, 284, 335, 390`; helper at L411). Inconsistent: the same pause bit is enforced on the outbound entries but not on the inbound entry reachable through executeAdapter.
- So while `CROSS_CHAIN_OPERATIONS_PAUSED` is set, the router path is blocked (`FlowPaused()`) but the identical forged message is accepted — and can still dispatch an outbound CCIP message — through `executeAdapter`.

## PoC (runnable, fork)

File `proj/foundry/poc/I8200MainnetForkPoC.t.sol`, test `test_4_197_crossChainPaused_routerBlocked_executeAdapterBypass`:

1. `vm.prank(0xA370...); core.setGlobalPauseMask(PauseMask.CROSS_CHAIN_OPERATIONS_PAUSED)` → `globalPauseMask() == 256` (1<<8).
2. Build forged `Any2EVMMessage` (TransferRequest: sourceChainSelector 4949039107694359620, sender abi.encode(vault), sourceChainId 42161, destinationChainId 1, sessionNonce 1, amount 777e18).
3. Router path: `vm.prank(core.crossChainRouter()); vault.ccipReceive(forged)` → revert selector == `FlowPaused()` (`0x...`).
4. `vm.prank(0x2AB1...); vault.executeAdapter(CROSS_CHAIN_ADAPTER_ID, abi.encodeCall(ICrossChainAdapter.onCCIPReceive, forged))` → success: state = 3 (`AwaitingSatelliteCompletion`), outbox dispatched, `settlementAllowedAt = type(uint256).max`.

Run:

```bash
forge test --fork-url https://ethereum-rpc.publicnode.com \
  --match-path foundry/poc/I8200MainnetForkPoC.t.sol -vv
```

Observed (fork block 26654870):
```
[PASS] test_4_197_crossChainPaused_routerBlocked_executeAdapterBypass() (gas: 614206)
Logs:
  globalPauseMask after: 256
  state after executeAdapter while paused: 3
  settlementAllowedAt after executeAdapter while paused: 115792089237316195423570985008687907853269984665640564039457584007913129639935
Suite result: ok. 5 passed; 0 failed; 0 skipped
```

Trace (`forge_trace_test34.txt`): `setGlobalPauseMask(256)` by `0xA370...` → `ccipReceive` (pranked router) reverts `FlowPaused()` → `executeAdapter` → delegatecall gateway `0x2d2Cf...` → adapter `0xEc2D...` → `onCCIPReceive` accepted → state 3 → outbox dispatched (live CCIP router call) → settlement locked to `type(uint256).max`.

## Impact (measured)

- With the emergency cross-chain pause bit set (1 of 1 tested pause states): 1/1 router-path attempts blocked (`FlowPaused()`), but the same forged transfer request through `executeAdapter` was accepted 1/1 times: state Idle → AwaitingSatelliteCompletion (3), a real outbound CCIP TransferApproval dispatched through the live router, `settlementAllowedAt` forced to `type(uint256).max` (settlement freeze).
- The emergency circuit breaker (`CROSS_CHAIN_OPERATIONS_PAUSED`) therefore does not stop the cross-chain adapter's state-changing inbound logic or its outbound message dispatch.

## Evidence

`forge_test_output_final.txt`, `forge_trace_test34.txt`, `onchain_state.json`, `verify_bytecode_output.txt`, `archive_logs_tx.json`; permission grant tx `0x71728ed9...` (block 25716563), wildcard adapter registration tx `0x2783b582...` (block 25709310).

## Recommended fix

Enforce the cross-chain pause on the inbound path: either in `executeAdapter` when `adapterId == CROSS_CHAIN_ADAPTER_ID` (check `CROSS_CHAIN_OPERATIONS_PAUSED`), or add `_checkCrossChainNotPaused(core)` at the top of `CrossChainAdapter.onCCIPReceive` (the outbound entries already do this). Add a regression test covering both entry points for bit 1<<8.

## Verdict detail

**WORKS ON MAINNET** — the pause state is an operator action (bit 1<<8; live mask is 0), reproduced in the fork test via the real `MEMBER|CORE_PAUSE_MANAGER` account and the real `setGlobalPauseMask`; the bypass of that contract-enforced pause is demonstrated end-to-end.
