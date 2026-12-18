import fs from "node:fs";
import path from "node:path";
import { CreditPulseApp } from "@/components/CreditPulseApp";
import type { SummaryData } from "@/lib/types";

export default function HomePage() {
  const summaryPath = path.join(process.cwd(), "public", "data", "summary.json");
  const summary: SummaryData = JSON.parse(fs.readFileSync(summaryPath, "utf-8"));
  return <CreditPulseApp summary={summary} />;
}
