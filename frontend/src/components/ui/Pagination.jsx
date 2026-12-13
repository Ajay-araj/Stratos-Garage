import Button from './Button';

export default function Pagination({ page, totalPages, onChange }) {
  if (!totalPages || totalPages < 2) return null;
  return (
    <div className="flex items-center justify-center gap-6 mt-12 text-gray-400 text-sm">
      <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>Previous</Button>
      <span>Page {page} of {totalPages}</span>
      <Button variant="outline" size="sm" disabled={page >= totalPages} onClick={() => onChange(page + 1)}>Next</Button>
    </div>
  );
}
