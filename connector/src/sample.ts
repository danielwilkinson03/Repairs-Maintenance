// Made-up data only. This test connector must never hold real records.
const DAY = 86_400_000;

export interface SampleItem {
  id: string;
  thing: string;
  part: string;
  lastDone: string;
  due: string;
  status: "due soon" | "good";
}

const day = (now: number, offset: number) =>
  new Date(now + offset * DAY).toISOString().slice(0, 10);

// Dates move with today so the test always has something coming due.
export function sampleItems(now: number): SampleItem[] {
  return [
    { id: "sample-tires", thing: "Sample car", part: "Tires", lastDone: day(now, -1400), due: day(now, 14), status: "due soon" },
    { id: "sample-furnace-filter", thing: "Sample house", part: "Furnace filter", lastDone: day(now, -20), due: day(now, 70), status: "good" },
    { id: "sample-haircut", thing: "Sample person", part: "Haircut", lastDone: day(now, -10), due: day(now, 32), status: "good" },
  ];
}
