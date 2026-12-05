export interface EngineeringBarDatum {
  id: string;
  label: string;
  value: number;
  highlighted?: boolean;
}

export default function EngineeringBarChart({
  data,
  unit,
  description,
}: {
  data: EngineeringBarDatum[];
  unit: string;
  description: string;
}) {
  const rows = data.filter((item) => Number.isFinite(item.value));
  if (rows.length === 0) return null;

  const maximum = Math.max(...rows.map((item) => Math.abs(item.value)));
  const signed = rows.some((item) => item.value < 0);
  const scale = maximum > 0 ? maximum : 1;
  const zeroPosition = signed ? 50 : 0;

  return (
    <figure className="engineering-bar-chart">
      <figcaption>{description} · {unit}</figcaption>
      <ol aria-label={description}>
        {rows.map((item) => {
          const width = (Math.abs(item.value) / scale) * (signed ? 50 : 100);
          const left = item.value < 0 ? zeroPosition - width : zeroPosition;
          return (
            <li key={item.id}>
              <div className="engineering-bar-chart__label">
                <span>{item.label}</span>
                <output>{item.value.toLocaleString(undefined, { maximumFractionDigits: 5 })} {unit}</output>
              </div>
              <div
                className={`engineering-bar-chart__track${signed ? " engineering-bar-chart__track--signed" : ""}`}
                aria-hidden="true"
              >
                <span
                  className={`engineering-bar-chart__bar${item.highlighted ? " engineering-bar-chart__bar--highlighted" : ""}`}
                  style={{ left: `${left}%`, width: `${width}%` }}
                  title={`${item.label}: ${item.value} ${unit}`}
                />
              </div>
            </li>
          );
        })}
      </ol>
    </figure>
  );
}
