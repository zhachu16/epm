/** Models opened before in this browser, newest first, for the Open dialog. */
export interface RecentModel {
  path: string;
  name: string;
}

const KEY = "epm-recent-models";
export const MAX_RECENT = 8;

export function addRecent(list: RecentModel[], model: RecentModel): RecentModel[] {
  return [model, ...list.filter((m) => m.path !== model.path)].slice(0, MAX_RECENT);
}

export function loadRecent(storage: Pick<Storage, "getItem"> = localStorage): RecentModel[] {
  try {
    const parsed: unknown = JSON.parse(storage.getItem(KEY) ?? "[]");
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((m): m is RecentModel => typeof m?.path === "string" && typeof m?.name === "string")
      .slice(0, MAX_RECENT);
  } catch {
    return [];
  }
}

/** Put ``model`` first in the stored list. */
export function rememberRecent(model: RecentModel, storage: Pick<Storage, "getItem" | "setItem"> = localStorage): void {
  try {
    storage.setItem(KEY, JSON.stringify(addRecent(loadRecent(storage), model)));
  } catch {
    // storage may be full or turned off: the list is a convenience
  }
}

export function forgetRecent(path: string, storage: Pick<Storage, "getItem" | "setItem"> = localStorage): void {
  try {
    storage.setItem(KEY, JSON.stringify(loadRecent(storage).filter((m) => m.path !== path)));
  } catch {
    // as above
  }
}
