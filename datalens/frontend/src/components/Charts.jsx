
import React from "react";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";

// Chart-specific color palettes
const CHART_PALETTES = {
  trend: {
    primary: "#38BDF8",
    secondary: "#0EA5E9",
    colors: ["#38BDF8", "#0EA5E9", "#7DD3FC", "#0284C7"],
  },

  category: {
    primary: "#A78BFA",
    secondary: "#8B5CF6",
    colors: ["#A78BFA", "#8B5CF6", "#C084FC", "#7C3AED"],
  },

  subcategory: {
    primary: "#34D399",
    secondary: "#10B981",
    colors: ["#34D399", "#10B981", "#6EE7B7", "#059669"],
  },

  region: {
    primary: "#FBBF24",
    secondary: "#F97316",
    colors: ["#FBBF24", "#F97316", "#FB923C", "#F59E0B"],
  },

  default: {
    primary: "#818CF8",
    secondary: "#6366F1",
    colors: ["#818CF8", "#6366F1", "#A78BFA", "#4F46E5"],
  },
};

const PIE_COLORS = [
  "#818CF8",
  "#34D399",
  "#FBBF24",
  "#38BDF8",
  "#F472B6",
  "#A78BFA",
  "#FB923C",
  "#2DD4BF",
  "#F87171",
  "#A3E635",
];

// Select a palette based on chart title or dataset label.
const getChartPalette = (chartData) => {
  const title = String(
    chartData.title ||
    chartData.chart_title ||
    chartData.name ||
    ""
  ).toLowerCase();

  const label = String(
    chartData.dataset_label || ""
  ).toLowerCase();

  const text = `${title} ${label}`;

  if (
    text.includes("trend") ||
    text.includes("monthly") ||
    text.includes("daily") ||
    text.includes("date") ||
    text.includes("time") ||
    text.includes("total_sales")
  ) {
    return CHART_PALETTES.trend;
  }

  if (
    text.includes("sub_category") ||
    text.includes("subcategory") ||
    text.includes("sub-category")
  ) {
    return CHART_PALETTES.subcategory;
  }

  if (
    text.includes("region") ||
    text.includes("state") ||
    text.includes("country")
  ) {
    return CHART_PALETTES.region;
  }

  if (
    text.includes("category") ||
    text.includes("segment")
  ) {
    return CHART_PALETTES.category;
  }

  return CHART_PALETTES.default;
};

export default function Charts({ chartData }) {
  if (
    !chartData ||
    !Array.isArray(chartData.labels) ||
    !Array.isArray(chartData.values) ||
    chartData.labels.length === 0
  ) {
    return (
      <div className="flex h-[300px] items-center justify-center text-sm text-gray-500">
        No chart data available.
      </div>
    );
  }

  // Chart configuration
  const labels = chartData.labels;
  const values = chartData.values;
  const chartType = chartData.chart_type || "bar";
  const datasetLabel = chartData.dataset_label || "Value";
  const chartSeries = Array.isArray(chartData.series)
    ? chartData.series.filter(
        (series) =>
          series &&
          typeof series.name === "string" &&
          Array.isArray(series.values) &&
          series.values.length === labels.length
      )
    : [];

  // Get chart-specific palette
  const palette = getChartPalette(chartData);

  // Detect percentage metrics
  const normalizedLabel = String(datasetLabel)
    .toLowerCase()
    .replace(/[_-]/g, " ")
    .trim();

  const isPercentage =
    chartData.value_format === "percentage" ||
    normalizedLabel.includes("rate") ||
    normalizedLabel.includes("percentage") ||
    normalizedLabel.includes("percent");

  // Prepare chart data
  const data = labels.map((label, index) => {
    const row = {
      name: String(label ?? "Unknown"),
      value: Number(values[index]) || 0,
    };
    chartSeries.forEach((series) => {
      row[series.key || series.name] = Number(series.values[index]) || 0;
    });
    return row;
  });

  // Format values
  const formatValue = (value) => {
    const numericValue = Number(value) || 0;

    if (isPercentage) {
      return `${numericValue.toFixed(2)}%`;
    }

    return numericValue.toLocaleString(undefined, {
      maximumFractionDigits: 2,
    });
  };

  // Custom tooltip
  const CustomTooltip = ({ active, payload, label }) => {
    if (!active || !payload?.length) return null;

    if (chartSeries.length > 1) {
      return (
        <div className="rounded-lg border border-white/10 bg-[#111827] px-3 py-2 shadow-xl">
          <p className="mb-1 max-w-[220px] truncate text-xs text-gray-300">{label}</p>
          <div className="space-y-1">
            {payload.map((item) => (
              <p key={item.dataKey} className="text-xs font-semibold text-white">
                {item.name}: <span style={{ color: item.color }}>{formatValue(item.value)}</span>
              </p>
            ))}
          </div>
        </div>
      );
    }

    const value = payload[0]?.value ?? 0;

    return (
      <div className="rounded-lg border border-white/10 bg-[#111827] px-3 py-2 shadow-xl">
        <p className="mb-1 max-w-[220px] truncate text-xs text-gray-300">
          {label}
        </p>

        <p className="text-sm font-semibold text-white">
          {datasetLabel}:{" "}
          <span style={{ color: palette.primary }}>
            {formatValue(value)}
          </span>
        </p>
      </div>
    );
  };

  // Axis formatting
  const yAxisFormatter = (value) => {
    if (isPercentage) {
      return `${Number(value).toFixed(0)}%`;
    }

    return Number(value).toLocaleString(undefined, {
      maximumFractionDigits: 0,
      notation: "compact",
    });
  };

  const commonAxisProps = {
    tick: {
      fill: "#6b7280",
      fontSize: 10,
    },
    axisLine: {
      stroke: "rgba(255,255,255,0.10)",
    },
    tickLine: false,
  };

  const chartMargin = {
    top: 8,
    right: 8,
    left: -12,
    bottom: 8,
  };

  const chartContainerClass = "h-[300px] w-full min-w-0";

  // BAR CHART
  if (chartType === "bar") {
    return (
      <div className={chartContainerClass}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={chartMargin}>
            <CartesianGrid
              strokeDasharray="3 3"
              stroke="rgba(255,255,255,0.08)"
              vertical={false}
            />

            <XAxis
              dataKey="name"
              {...commonAxisProps}
              interval="preserveStartEnd"
              tickMargin={8}
              minTickGap={12}
            />

            <YAxis
              tickFormatter={yAxisFormatter}
              {...commonAxisProps}
              width={52}
              domain={[0, "auto"]}
            />

            <Tooltip
              content={<CustomTooltip />}
              cursor={{ fill: `${palette.primary}15` }}
            />

            <Legend
              wrapperStyle={{
                fontSize: "11px",
                paddingTop: "4px",
              }}
            />

            <Bar
              dataKey="value"
              name={datasetLabel}
              radius={[5, 5, 0, 0]}
              maxBarSize={56}
            >
              {data.map((_, index) => (
                <Cell
                  key={`bar-${index}`}
                  fill={
                    palette.colors[
                      index % palette.colors.length
                    ]
                  }
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    );
  }

  // LINE CHART
  if (chartType === "line") {
    return (
      <div className={chartContainerClass}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={chartMargin}>
            <CartesianGrid
              strokeDasharray="3 3"
              stroke="rgba(255,255,255,0.08)"
            />

            <XAxis
              dataKey="name"
              {...commonAxisProps}
              interval="preserveStartEnd"
              tickMargin={8}
              minTickGap={12}
            />

            <YAxis
              tickFormatter={yAxisFormatter}
              {...commonAxisProps}
              width={52}
            />

            <Tooltip content={<CustomTooltip />} />

            <Legend
              wrapperStyle={{
                fontSize: "11px",
                paddingTop: "4px",
              }}
            />

            {chartSeries.length > 1
              ? chartSeries.map((series, index) => (
                  <Line
                    key={series.key || series.name}
                    type="monotone"
                    dataKey={series.key || series.name}
                    name={series.name}
                    stroke={palette.colors[index % palette.colors.length]}
                    strokeWidth={2.5}
                    dot={{ r: 3 }}
                    activeDot={{ r: 5 }}
                  />
                ))
              : (
                  <Line
                    type="monotone"
                    dataKey={chartSeries.length === 1 ? (chartSeries[0].key || chartSeries[0].name) : "value"}
                    name={chartSeries.length === 1 ? chartSeries[0].name : datasetLabel}
                    stroke={palette.primary}
                    strokeWidth={2.5}
                    dot={{
                      r: 3,
                      fill: palette.primary,
                      stroke: palette.primary,
                    }}
                    activeDot={{
                      r: 5,
                      fill: palette.secondary,
                    }}
                  />
                )}
          </LineChart>
        </ResponsiveContainer>
      </div>
    );
  }

  // PIE CHART
  if (chartType === "pie") {
    return (
      <div className={chartContainerClass}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="value"
              nameKey="name"
              cx="50%"
              cy="46%"
              outerRadius={92}
              paddingAngle={2}
              label={({ name, value }) =>
                `${name}: ${formatValue(value)}`
              }
              labelLine={false}
              style={{
                fontSize: 10,
                fill: "#9ca3af",
              }}
            >
              {data.map((_, index) => (
                <Cell
                  key={`pie-${index}`}
                  fill={
                    PIE_COLORS[
                      index % PIE_COLORS.length
                    ]
                  }
                  stroke="#111827"
                  strokeWidth={2}
                />
              ))}
            </Pie>

            <Tooltip content={<CustomTooltip />} />

            <Legend
              verticalAlign="bottom"
              wrapperStyle={{
                fontSize: "10px",
                paddingTop: "2px",
              }}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>
    );
  }

  // FALLBACK CHART
  return (
    <div className={chartContainerClass}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={chartMargin}>
          <CartesianGrid
            strokeDasharray="3 3"
            stroke="rgba(255,255,255,0.08)"
            vertical={false}
          />

          <XAxis
            dataKey="name"
            {...commonAxisProps}
          />

          <YAxis
            tickFormatter={yAxisFormatter}
            {...commonAxisProps}
            width={52}
          />

          <Tooltip content={<CustomTooltip />} />

          <Bar
            dataKey="value"
            name={datasetLabel}
            radius={[5, 5, 0, 0]}
            maxBarSize={56}
          >
            {data.map((_, index) => (
              <Cell
                key={`fallback-${index}`}
                fill={
                  palette.colors[
                    index % palette.colors.length
                  ]
                }
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
