import React, { Suspense } from 'react';
import { Outlet } from 'react-router-dom';
import Navbar from './Navbar';
import Footer from './Footer';

const Loading = () => (
  <div className="min-h-screen flex items-center justify-center">
    <div className="animate-spin rounded-full h-10 w-10 border-t-2 border-b-2 border-white" />
  </div>
);

const Layout = () => {
  return (
    <div className="min-h-screen flex flex-col selection:bg-white/30 selection:text-white">
      <Navbar />
      
      <main className="flex-grow pt-20"> {/* pt-20 to account for fixed navbar */}
        <Suspense fallback={<Loading />}>
          <Outlet />
        </Suspense>
      </main>
      
      <Footer />
    </div>
  );
};

export default Layout;
