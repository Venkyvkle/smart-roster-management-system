const FIRST_SUPPORTED_YEAR = 2020;

export const MONTH_OPTIONS = Array.from({ length: 12 }, (_, index) => ({
  value: index + 1,
  label: new Intl.DateTimeFormat("en-US", { month: "long" }).format(
    new Date(2020, index, 1)
  ),
}));

export function getYearOptions(currentYear = new Date().getFullYear()) {
  const lastYear = Math.min(9999, Math.max(2027, currentYear + 10));
  return Array.from(
    { length: lastYear - FIRST_SUPPORTED_YEAR + 1 },
    (_, index) => FIRST_SUPPORTED_YEAR + index
  );
}
