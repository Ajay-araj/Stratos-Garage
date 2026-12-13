import { create } from 'zustand';
import { persist } from 'zustand/middleware';

/** Item count for the navbar badge. The cart itself lives in the backend. */
const useCartStore = create(
  persist(
    (set) => ({
      itemCount: 0,
      setItemCount: (count) => set({ itemCount: count }),
      clearCount: () => set({ itemCount: 0 }),
    }),
    { name: 'cart-storage', partialize: ({ itemCount }) => ({ itemCount }) },
  ),
);

export default useCartStore;
