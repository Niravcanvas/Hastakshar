import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";
import { resetSessionForTests } from "@/lib/session";
import { installFakeIndexedDb } from "./fakeIndexedDb";

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: vi.fn(),
    replace: vi.fn(),
    prefetch: vi.fn(),
  }),
  usePathname: () => "/talk",
  useSearchParams: () => new URLSearchParams(),
}));

beforeEach(() => {
  localStorage.clear();
  resetSessionForTests();
  installFakeIndexedDb();
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});
