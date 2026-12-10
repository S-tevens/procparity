export function affectedObservations(diff) {
  return Object.entries(diff).flatMap(([field, values]) => {
    if (field !== "changes") {
      const labels = { result: "What it returned", shape: "Kind of result", error: "Error code (SQLSTATE)" };
      return [{ label: labels[field] || field, ...values }];
    }
    const expected = values.expected || {};
    const actual = values.actual || {};
    return [...new Set([...Object.keys(expected), ...Object.keys(actual)])]
      .filter((table) => JSON.stringify(expected[table]) !== JSON.stringify(actual[table]))
      .map((table) => ({ label: `Rows in ${table} afterwards`, table, expected: expected[table], actual: actual[table] }));
  });
}
