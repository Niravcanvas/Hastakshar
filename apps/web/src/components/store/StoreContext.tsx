"use client";

import { createContext, useContext, useState, type ReactNode } from "react";
import type { PublicPiece } from "@/lib/api";

export interface BagLineItem {
  product: PublicPiece;
  quantity: number;
}

interface StoreContextValue {
  searchQuery: string;
  setSearchQuery: (value: string) => void;
  bagItems: BagLineItem[];
  addToBag: (product: PublicPiece) => void;
  removeFromBag: (productId: string) => void;
  clearBag: () => void;
}

const StoreContext = createContext<StoreContextValue | null>(null);

export function StoreProvider({ children }: { children: ReactNode }) {
  const [searchQuery, setSearchQuery] = useState("");
  const [bagItems, setBagItems] = useState<BagLineItem[]>([]);

  const addToBag = (product: PublicPiece) => {
    setBagItems((prev) => {
      const existing = prev.find((item) => item.product.id === product.id);
      if (existing) {
        return prev.map((item) =>
          item.product.id === product.id ? { ...item, quantity: item.quantity + 1 } : item
        );
      }
      return [...prev, { product, quantity: 1 }];
    });
  };

  const removeFromBag = (productId: string) => {
    setBagItems((prev) => prev.filter((item) => item.product.id !== productId));
  };

  const clearBag = () => setBagItems([]);

  return (
    <StoreContext.Provider
      value={{
        searchQuery,
        setSearchQuery,
        bagItems,
        addToBag,
        removeFromBag,
        clearBag,
      }}
    >
      {children}
    </StoreContext.Provider>
  );
}

export function useStore(): StoreContextValue {
  const ctx = useContext(StoreContext);
  if (!ctx) {
    throw new Error("useStore must be used inside StoreProvider");
  }
  return ctx;
}
