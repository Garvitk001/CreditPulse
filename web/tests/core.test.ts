import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { test } from "node:test";

import { isDeterministicTreatment } from "../src/lib/flags";
import { sanitizeCsvCell } from "../src/lib/format";
import { computeBreakevenPd, simulatePortfolioCutoffs } from "../src/lib/simulator";
import type { PortfolioData } from "../src/lib/types";

const portfolioPath = path.join(process.cwd(), "public", "data", "portfolio.json");
const portfolio: PortfolioData = JSON.parse(fs.readFileSync(portfolioPath, "utf8"));

test("sanitizeCsvCell neutralizes spreadsheet formula injection", () => {
  assert.equal(sanitizeCsvCell("=CMD|' /C calc'!A0"), "'=CMD|' /C calc'!A0");
  assert.equal(sanitizeCsvCell("+SUM(A1:A2)"), "'+SUM(A1:A2)");
  assert.equal(sanitizeCsvCell("-10+2"), "'-10+2");
  assert.equal(sanitizeCsvCell("@HYPERLINK(1)"), "'@HYPERLINK(1)");
  assert.equal(sanitizeCsvCell("a,b"), '"a,b"');
  assert.equal(sanitizeCsvCell(-42), "-42");
  assert.equal(sanitizeCsvCell(null), "");
});

test("computeBreakevenPd clips negative spread to zero", () => {
  assert.equal(computeBreakevenPd(10, 14, 70, 1500, 500000), 0);
  const std = computeBreakevenPd(18, 8, 70, 1500, 500000);
  assert.ok(std > 0.11 && std < 0.13);
});

test("simulatePortfolioCutoffs rejects strictly at cutoff=0 and matches verified presets", () => {
  const zeroPortfolio: PortfolioData = {
    n: 1,
    dict: { contractTypes: ["Cash loans"], incomeTypes: ["Working"], riskGrades: ["A"], reasons: ["x"] },
    presets: { prime: [], thin: [], flagged: [] },
    cols: {
      id: [1],
      flags: [0],
      ewsCount: [0],
      contract: [0],
      incomeType: [0],
      grade: [0],
      income: [100000],
      credit: [200000],
      dti: [0.1],
      ext2: [0.5],
      overdue: [0],
      ccUtil: [null],
      dpd6m: [0],
      pd: [0.0],
      pdLr: [null],
      r1: [0],
      s1: [0],
      r2: [0],
      s2: [0],
      r3: [0],
      s3: [0],
    },
  };
  const zeroSim = simulatePortfolioCutoffs(zeroPortfolio, {
    selectedCutoffPct: 0,
    yieldPct: 10,
    cofPct: 14,
    lgdPct: 70,
    opsCost: 1500,
    ccfPct: 65,
    eadMode: "contract_aware",
  });
  assert.equal(zeroSim.current.approvedCount, 0);

  const std = simulatePortfolioCutoffs(portfolio, {
    selectedCutoffPct: 12,
    yieldPct: 18,
    cofPct: 8,
    lgdPct: 70,
    opsCost: 1500,
    ccfPct: 65,
    eadMode: "contract_aware",
  });
  assert.equal(std.optimal.cutoffPct, 12);
  assert.equal(std.optimal.approvedCount, 37007);

  const rec = simulatePortfolioCutoffs(portfolio, {
    selectedCutoffPct: 8.5,
    yieldPct: 18,
    cofPct: 10,
    lgdPct: 85,
    opsCost: 1500,
    ccfPct: 75,
    eadMode: "contract_aware",
  });
  assert.equal(rec.optimal.cutoffPct, 8.5);

  const grw = simulatePortfolioCutoffs(portfolio, {
    selectedCutoffPct: 19.5,
    yieldPct: 22,
    cofPct: 7,
    lgdPct: 60,
    opsCost: 1500,
    ccfPct: 60,
    eadMode: "contract_aware",
  });
  assert.equal(grw.optimal.cutoffPct, 19.5);
});

test("deterministic 80/20 hash stays stable across runs", () => {
  const a = isDeterministicTreatment(100011, 80);
  const b = isDeterministicTreatment(100011, 80);
  assert.equal(a, b);
});
