// Self-test helper: forces an early init failure before autoCalibrate so the
// in-page auto-retry + Retry button path can be tested without running the full
// exploit/OOM-prone page on every reload.
globalThis.KRAKEN_SELFTEST_EARLY = true;
globalThis.POC_ROUNDS = 24;

function poc_prepare() {}

function poc_run() {
  return [];
}

function poc_done() {
  return false;
}
