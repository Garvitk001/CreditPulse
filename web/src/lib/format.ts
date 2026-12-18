export function fmtInt(n: number): string {
  return Math.round(n).toLocaleString("en-US");
}

export function fmtDec(n: number, d = 2): string {
  return n.toLocaleString("en-US", {
    minimumFractionDigits: d,
    maximumFractionDigits: d,
  });
}

export function fmtPct(n: number, d = 2): string {
  return `${n.toFixed(d)}%`;
}

export function fmtMillions(n: number, d = 1): string {
  return `${fmtDec(n / 1e6, d)}M`;
}

export function fmtBillions(n: number, d = 2): string {
  return `${(n / 1e9).toFixed(d)}B`;
}

export function downloadCsv(filename: string, headers: string[], rows: Array<Array<string | number | null | undefined>>): void {
  const escapeCell = (v: string | number | null | undefined): string => {
    if (v === null || v === undefined) return "";
    const s = String(v);
    if (/[",\n\r]/.test(s)) return `"${s.replaceAll('"', '""')}"`;
    return s;
  };
  const lines = [
    headers.map(escapeCell).join(","),
    ...rows.map((r) => r.map(escapeCell).join(",")),
  ];
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export type Tone = "neutral" | "green" | "amber" | "red";

export function gradeTone(grade: string): Tone {
  if (grade.startsWith("A") || grade.startsWith("B")) return "green";
  if (grade.startsWith("C")) return "amber";
  return "red";
}
