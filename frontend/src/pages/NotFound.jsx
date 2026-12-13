import { Link } from 'react-router-dom';
import Button from '../components/ui/Button';

export default function NotFound() {
  return (
    <div className="min-h-screen flex flex-col items-center justify-center text-center px-4">
      <h1 className="text-6xl font-display font-bold text-white mb-4">404</h1>
      <p className="text-gray-400 mb-8">This page does not exist.</p>
      <Link to="/products"><Button>VIEW PRODUCTS</Button></Link>
    </div>
  );
}
