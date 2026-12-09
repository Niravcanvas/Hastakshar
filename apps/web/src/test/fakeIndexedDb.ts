type Listener = (event: unknown) => void;

class FakeEventTarget {
  private readonly listeners = new Map<string, Set<Listener>>();

  addEventListener(type: string, listener: Listener): void {
    let set = this.listeners.get(type);
    if (!set) {
      set = new Set();
      this.listeners.set(type, set);
    }
    set.add(listener);
  }

  removeEventListener(type: string, listener: Listener): void {
    this.listeners.get(type)?.delete(listener);
  }

  dispatch(type: string, eventObj: Record<string, unknown> = {}): void {
    const event = { type, target: this, currentTarget: this, ...eventObj };
    const propHandler = (this as Record<string, unknown>)[`on${type}`];
    if (typeof propHandler === "function") {
      (propHandler as Listener)(event);
    }
    const set = this.listeners.get(type);
    if (set) {
      for (const listener of Array.from(set)) {
        listener(event);
      }
    }
  }
}

interface StoreBacking {
  keyPath: string;
  autoIncrement: boolean;
  nextSeq: number;
  records: Map<IDBValidKey, unknown>;
}

class FakeRequest<T = unknown> extends FakeEventTarget {
  result!: T;
  error: DOMException | null = null;
  readyState: "pending" | "done" = "pending";
  source: unknown = null;
  transaction: FakeTransaction | null = null;
  onsuccess: Listener | null = null;
  onerror: Listener | null = null;
}

class FakeOpenRequest extends FakeRequest<FakeDatabase> {
  onupgradeneeded: Listener | null = null;
  onblocked: Listener | null = null;
}

class FakeObjectStore {
  readonly name: string;
  readonly keyPath: string;
  readonly autoIncrement: boolean;
  private readonly backing: StoreBacking;
  private readonly tx: FakeTransaction;

  constructor(name: string, backing: StoreBacking, tx: FakeTransaction) {
    this.name = name;
    this.keyPath = backing.keyPath;
    this.autoIncrement = backing.autoIncrement;
    this.backing = backing;
    this.tx = tx;
  }

  add(value: Record<string, unknown>): FakeRequest<IDBValidKey> {
    const cloned = structuredCloneValue(value) as Record<string, unknown>;
    let key = cloned[this.keyPath] as IDBValidKey | undefined;
    if (key === undefined && this.autoIncrement) {
      key = this.backing.nextSeq++;
      cloned[this.keyPath] = key;
    }
    const req = new FakeRequest<IDBValidKey>();
    req.source = this;
    req.transaction = this.tx;
    this.tx.enqueue(() => {
      if (key === undefined || this.backing.records.has(key)) {
        req.error = new DOMException("ConstraintError", "ConstraintError");
        req.readyState = "done";
        req.dispatch("error", { target: req });
        return;
      }
      this.backing.records.set(key, cloned);
      req.result = key;
      req.readyState = "done";
      req.dispatch("success", { target: req });
    });
    return req;
  }

  put(value: Record<string, unknown>): FakeRequest<IDBValidKey> {
    const cloned = structuredCloneValue(value) as Record<string, unknown>;
    let key = cloned[this.keyPath] as IDBValidKey | undefined;
    if (key === undefined && this.autoIncrement) {
      key = this.backing.nextSeq++;
      cloned[this.keyPath] = key;
    }
    const req = new FakeRequest<IDBValidKey>();
    req.source = this;
    req.transaction = this.tx;
    this.tx.enqueue(() => {
      if (key === undefined) {
        req.error = new DOMException("DataError", "DataError");
        req.readyState = "done";
        req.dispatch("error", { target: req });
        return;
      }
      this.backing.records.set(key, cloned);
      req.result = key;
      req.readyState = "done";
      req.dispatch("success", { target: req });
    });
    return req;
  }

  get(key: IDBValidKey): FakeRequest<unknown> {
    const req = new FakeRequest<unknown>();
    req.source = this;
    req.transaction = this.tx;
    this.tx.enqueue(() => {
      req.result = structuredCloneValue(this.backing.records.get(key));
      req.readyState = "done";
      req.dispatch("success", { target: req });
    });
    return req;
  }

  getAll(): FakeRequest<unknown[]> {
    const req = new FakeRequest<unknown[]>();
    req.source = this;
    req.transaction = this.tx;
    this.tx.enqueue(() => {
      req.result = Array.from(this.backing.records.values()).map((item) =>
        structuredCloneValue(item)
      );
      req.readyState = "done";
      req.dispatch("success", { target: req });
    });
    return req;
  }

  count(): FakeRequest<number> {
    const req = new FakeRequest<number>();
    req.source = this;
    req.transaction = this.tx;
    this.tx.enqueue(() => {
      req.result = this.backing.records.size;
      req.readyState = "done";
      req.dispatch("success", { target: req });
    });
    return req;
  }

  delete(key: IDBValidKey): FakeRequest<undefined> {
    const req = new FakeRequest<undefined>();
    req.source = this;
    req.transaction = this.tx;
    this.tx.enqueue(() => {
      this.backing.records.delete(key);
      req.result = undefined;
      req.readyState = "done";
      req.dispatch("success", { target: req });
    });
    return req;
  }

  clear(): FakeRequest<undefined> {
    const req = new FakeRequest<undefined>();
    req.source = this;
    req.transaction = this.tx;
    this.tx.enqueue(() => {
      this.backing.records.clear();
      req.result = undefined;
      req.readyState = "done";
      req.dispatch("success", { target: req });
    });
    return req;
  }
}

class FakeTransaction extends FakeEventTarget {
  readonly db: FakeDatabase;
  readonly mode: IDBTransactionMode;
  readonly objectStoreNames: DOMStringList;
  error: DOMException | null = null;
  oncomplete: Listener | null = null;
  onerror: Listener | null = null;
  onabort: Listener | null = null;
  private pending = 0;
  private completed = false;

  constructor(db: FakeDatabase, storeNames: string[], mode: IDBTransactionMode) {
    super();
    this.db = db;
    this.mode = mode;
    this.objectStoreNames = makeDomStringList(storeNames);
  }

  objectStore(name: string): FakeObjectStore {
    const backing = this.db.stores.get(name);
    if (!backing) {
      throw new DOMException(`Object store ${name} not found`, "NotFoundError");
    }
    return new FakeObjectStore(name, backing, this);
  }

  enqueue(task: () => void): void {
    this.pending += 1;
    queueMicrotask(() => {
      task();
      this.pending -= 1;
      if (this.pending === 0 && !this.completed) {
        this.completed = true;
        queueMicrotask(() => {
          this.dispatch("complete");
        });
      }
    });
  }

  finishImmediatelyIfIdle(): void {
    if (this.pending === 0 && !this.completed) {
      this.completed = true;
      queueMicrotask(() => {
        this.dispatch("complete");
      });
    }
  }

  abort(): void {
    if (this.completed) return;
    this.completed = true;
    this.dispatch("abort");
  }
}

class FakeDatabase extends FakeEventTarget {
  readonly name: string;
  version: number;
  readonly stores: Map<string, StoreBacking>;
  onversionchange: Listener | null = null;

  constructor(name: string, version: number, stores: Map<string, StoreBacking>) {
    super();
    this.name = name;
    this.version = version;
    this.stores = stores;
  }

  get objectStoreNames(): DOMStringList {
    return makeDomStringList(Array.from(this.stores.keys()));
  }

  createObjectStore(
    name: string,
    options?: IDBObjectStoreParameters
  ): FakeObjectStore {
    const backing: StoreBacking = {
      keyPath: typeof options?.keyPath === "string" ? options.keyPath : "id",
      autoIncrement: Boolean(options?.autoIncrement),
      nextSeq: 1,
      records: new Map(),
    };
    this.stores.set(name, backing);
    const dummyTx = new FakeTransaction(this, [name], "versionchange");
    return new FakeObjectStore(name, backing, dummyTx);
  }

  transaction(
    storeNames: string | string[],
    mode: IDBTransactionMode = "readonly"
  ): FakeTransaction {
    const names = Array.isArray(storeNames) ? storeNames : [storeNames];
    const tx = new FakeTransaction(this, names, mode);
    queueMicrotask(() => tx.finishImmediatelyIfIdle());
    return tx;
  }

  close(): void {}
}

function makeDomStringList(items: string[]): DOMStringList {
  const list = [...items] as unknown as DOMStringList & {
    contains: (name: string) => boolean;
    item: (index: number) => string | null;
  };
  list.contains = (name: string) => items.includes(name);
  list.item = (index: number) => items[index] ?? null;
  return list;
}

function structuredCloneValue(value: unknown): unknown {
  if (value === null || typeof value !== "object") return value;
  if (value instanceof ArrayBuffer) {
    return value.slice(0);
  }
  if (Array.isArray(value)) {
    return value.map(structuredCloneValue);
  }
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(value)) {
    out[k] = structuredCloneValue(v);
  }
  return out;
}

export class FakeIDBFactory {
  private readonly databases = new Map<
    string,
    { version: number; stores: Map<string, StoreBacking> }
  >();

  open(name: string, version = 1): IDBOpenDBRequest {
    const req = new FakeOpenRequest();
    queueMicrotask(() => {
      let entry = this.databases.get(name);
      const needsUpgrade = !entry || entry.version < version;
      if (!entry) {
        entry = { version, stores: new Map() };
        this.databases.set(name, entry);
      }
      const oldVersion = needsUpgrade && entry.version === version ? 0 : entry.version;
      entry.version = version;
      const db = new FakeDatabase(name, version, entry.stores);
      req.result = db;
      if (needsUpgrade) {
        const upgradeTx = new FakeTransaction(db, Array.from(db.stores.keys()), "versionchange");
        req.transaction = upgradeTx;
        req.dispatch("upgradeneeded", {
          oldVersion,
          newVersion: version,
          target: req,
        });
      }
      req.readyState = "done";
      req.dispatch("success", { target: req });
    });
    return req as unknown as IDBOpenDBRequest;
  }

  deleteDatabase(name: string): IDBOpenDBRequest {
    const req = new FakeOpenRequest();
    queueMicrotask(() => {
      this.databases.delete(name);
      req.readyState = "done";
      req.dispatch("success", { target: req });
    });
    return req as unknown as IDBOpenDBRequest;
  }
}

export function installFakeIndexedDb(): FakeIDBFactory {
  const factory = new FakeIDBFactory();
  Object.defineProperty(globalThis, "indexedDB", {
    configurable: true,
    writable: true,
    value: factory,
  });
  return factory;
}
