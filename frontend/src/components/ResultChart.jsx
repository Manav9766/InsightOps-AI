import {
  BarChart,
  Bar,
  LineChart,
  Line,
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";

function ResultChart({ chart }) {
  if (!chart || !chart.data || chart.data.length === 0) {
    return null;
  }

  if (chart.type === "bar") {
    return (
      <div className="result-box chart-panel">
        <h3>{chart.title}</h3>

        <div className="chart-container">
          <ResponsiveContainer width="100%" height={228}>
            <BarChart data={chart.data}>
              <CartesianGrid vertical={false} stroke="var(--chart-grid)" strokeDasharray="3 4" />
              <XAxis dataKey={chart.x_key} tick={{ fill: "var(--muted)", fontSize: 11 }} tickLine={false} axisLine={false} />
              <YAxis width={42} tick={{ fill: "var(--muted)", fontSize: 11 }} tickLine={false} axisLine={false} />
              <Tooltip />
              <Bar
                dataKey={chart.y_key}
                fill="var(--chart-bar)" radius={[5, 5, 0, 0]} maxBarSize={46}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    );
  }

  if (chart.type === "line") {
    return (
      <div className="result-box chart-panel">
        <h3>{chart.title}</h3>

        <div className="chart-container">
          <ResponsiveContainer width="100%" height={228}>
            <LineChart data={chart.data}>
              <CartesianGrid vertical={false} stroke="var(--chart-grid)" strokeDasharray="3 4" />
              <XAxis dataKey={chart.x_key} tick={{ fill: "var(--muted)", fontSize: 11 }} tickLine={false} axisLine={false} />
              <YAxis width={42} tick={{ fill: "var(--muted)", fontSize: 11 }} tickLine={false} axisLine={false} />
              <Tooltip />

              <Line
                type="monotone"
                stroke="var(--chart-bar)"
                strokeWidth={3}
                dataKey={chart.y_key}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    );
  }

  if (chart.type === "histogram") {
    return (
      <div className="result-box chart-panel">
        <h3>{chart.title}</h3>

        <div className="chart-container">
          <ResponsiveContainer width="100%" height={228}>
            <BarChart data={chart.data}>
              <CartesianGrid vertical={false} stroke="var(--chart-grid)" strokeDasharray="3 4" />
              <XAxis
                dataKey={chart.x_key}
                angle={-20}
                textAnchor="end"
                height={70}
              />
              <YAxis allowDecimals={false} />
              <Tooltip />
              <Bar
                dataKey={chart.y_key}
                fill="var(--chart-bar)" radius={[5, 5, 0, 0]} maxBarSize={46}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    );
  }
  if (chart.type === "scatter") {
  return (
    <div className="result-box chart-panel">
      <h3>{chart.title}</h3>

      <div className="chart-container">
        <ResponsiveContainer width="100%" height={228}>
          <ScatterChart>
            <CartesianGrid vertical={false} stroke="var(--chart-grid)" strokeDasharray="3 4" />

            <XAxis
              type="number"
              dataKey={chart.x_key}
              name={chart.x_key}
            />

            <YAxis
              type="number"
              dataKey={chart.y_key}
              name={chart.y_key}
            />

            <Tooltip cursor={{ strokeDasharray: "3 3" }} />

            <Scatter data={chart.data} fill="var(--chart-bar)" />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

  return null;
}

export default ResultChart;
