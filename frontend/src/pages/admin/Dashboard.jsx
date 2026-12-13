import React from 'react';
import { ADMIN_URL } from '../../services/api';
import GlassCard from '../../components/ui/GlassCard';

const SECTIONS = [
  ['Users', 'users/user/'],
  ['Seller approval', 'sellers/seller/'],
  ['Products', 'products/product/'],
  ['Categories', 'products/category/'],
  ['Orders', 'orders/order/'],
  ['Payments', 'payments/payment/'],
];

export default function AdminDashboard() {
  return (
    <div className="p-8 max-w-7xl mx-auto pt-24 min-h-screen">
      <h1 className="text-3xl font-display font-bold text-white mb-2">SYSTEM ADMIN</h1>
      <p className="text-gray-400 mb-8">Each section opens the admin site, which asks you to sign in separately.</p>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {SECTIONS.map(([label, path]) => (
          <a key={path} href={ADMIN_URL + path} target="_blank" rel="noreferrer">
            <GlassCard className="p-6 text-white font-bold uppercase hover:bg-white/5 transition-colors">{label}</GlassCard>
          </a>
        ))}
      </div>
    </div>
  );
}
