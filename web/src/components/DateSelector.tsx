export default function DateSelector({
  value,
  latestRecord,
  onChange,
}: {
  value: string;
  latestRecord?: string | null;
  onChange: (d: string) => void;
}) {
  const now = new Date();
  const today = [
    now.getFullYear(),
    String(now.getMonth() + 1).padStart(2, "0"),
    String(now.getDate()).padStart(2, "0"),
  ].join("-");
  const maxDate = latestRecord && latestRecord > today ? latestRecord : today;

  return (
    <label className="datefield">
      <span>As of</span>
      <input
        type="date" value={value} max={maxDate} aria-label="As-of date"
        onChange={(e) => {
          if (e.currentTarget.validity.valid) onChange(e.currentTarget.value);
        }}
      />
    </label>
  );
}
