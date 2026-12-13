import { describe, expect, it } from "vitest";
import {
  formatArea,
  formatCoords,
  formatDate,
  formatDateTime,
  formatNumber,
  severityLabels,
} from "./format";

describe("formats d'affichage", () => {
  it("formate les dates ISO en fuseau local", () => {
    expect(formatDate("2026-12-04T10:00:00Z")).toBe("04/12/2026");
    expect(formatDate(null)).toBe("—");
    expect(formatDateTime("2026-12-04T10:00:00Z")).toMatch(/04\/12\/2026/);
  });

  it("formate les nombres à la française", () => {
    expect(formatNumber(12.345, { digits: 2 })).toBe("12,35");
    expect(formatNumber(1234)).toMatch(/1\s?234/);
    expect(formatNumber(null)).toBe("—");
  });

  it("affiche la surface en hectares avec l'unité visible", () => {
    expect(formatArea(2.5)).toBe("2,50 ha");
    expect(formatArea(0.25)).toBe("0,25 ha");
  });

  it("affiche les coordonnées avec hémisphères", () => {
    expect(formatCoords(6.3654, 2.4183)).toBe("6,3654° N, 2,4183° E");
    expect(formatCoords(-6.3654, -2.4183)).toBe("6,3654° S, 2,4183° W");
  });

  it("expose les libellés de gravité en français", () => {
    expect(severityLabels.high).toBe("Élevée");
    expect(severityLabels.medium).toBe("Moyenne");
    expect(severityLabels.low).toBe("Faible");
  });
});
