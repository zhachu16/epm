import { describe, expect, it } from "vitest";
import { addRecent, forgetRecent, loadRecent, MAX_RECENT, rememberRecent } from "./recent";

function memory(initial?: string) {
  const items = new Map<string, string>(initial === undefined ? [] : [["epm-recent-models", initial]]);
  return {
    getItem: (k: string) => items.get(k) ?? null,
    setItem: (k: string, v: string) => void items.set(k, v),
  };
}

describe("recent models", () => {
  it("puts the latest first, once, and keeps a few", () => {
    let list = addRecent([], { path: "/a", name: "A" });
    list = addRecent(list, { path: "/b", name: "B" });
    list = addRecent(list, { path: "/a", name: "A again" });
    expect(list).toEqual([
      { path: "/a", name: "A again" },
      { path: "/b", name: "B" },
    ]);
    for (let i = 0; i < 20; i++) list = addRecent(list, { path: `/${i}`, name: `${i}` });
    expect(list).toHaveLength(MAX_RECENT);
  });

  it("survives bad storage and forgets on request", () => {
    expect(loadRecent(memory("not json"))).toEqual([]);
    expect(loadRecent(memory('{"path": "/a"}'))).toEqual([]);
    expect(loadRecent(memory('[{"path": "/a", "name": "A"}, {"path": 3}]'))).toEqual([{ path: "/a", name: "A" }]);
    const storage = memory();
    rememberRecent({ path: "/a", name: "A" }, storage);
    rememberRecent({ path: "/b", name: "B" }, storage);
    forgetRecent("/a", storage);
    expect(loadRecent(storage)).toEqual([{ path: "/b", name: "B" }]);
  });
});
