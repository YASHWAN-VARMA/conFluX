export default function DateSelector({
  value,
  onChange,
}: {
  value: string;
  onChange: (d: string) => void;
}) {
  return (
    <label className="datefield">
      <span>As of</span>
      <input
        type="date" value={value} aria-label="As-of date"
        onChange={(e) => e.target.value && onChange(e.target.value)}
      />
    </label>
  );
}
