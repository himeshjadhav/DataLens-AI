import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
 Tooltip,
  CartesianGrid,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
} from "recharts";

const COLORS = [
  "#6366F1",
  "#8B5CF6",
  "#06B6D4",
  "#10B981",
];

export default function Charts({
  chartData,
}) {

  if (
    !chartData ||
    !chartData.labels ||
    !chartData.values ||
    chartData.labels.length === 0
  ) {

    return (

      <div className="
        text-center
        text-gray-400
        py-10
      ">
        No chart data available
      </div>
    );
  }

  const data =
    chartData.labels.map(
      (label, index) => ({
        name: label,
        value:
          Number(
            chartData.values[index]
          ) || 0,
      })
    );

  if (
    chartData.chart_type === "line"
  ) {

    return (

      <ResponsiveContainer
        width="100%"
        height={400}
      >

        <LineChart data={data}>

          <CartesianGrid
            strokeDasharray="3 3"
            stroke="#1F2937"
          />

          <XAxis dataKey="name" />

          <YAxis />

          <Tooltip />

          <Line
            type="monotone"
            dataKey="value"
            stroke="#6366F1"
            strokeWidth={3}
          />

        </LineChart>

      </ResponsiveContainer>
    );
  }

  if (
    chartData.chart_type === "pie"
  ) {

    return (

      <ResponsiveContainer
        width="100%"
        height={400}
      >

        <PieChart>

          <Pie
            data={data}
            dataKey="value"
            nameKey="name"
            outerRadius={120}
          >

            {
              data.map(
                (_, index) => (

                  <Cell
                    key={index}
                    fill={
                      COLORS[
                        index %
                        COLORS.length
                      ]
                    }
                  />
                )
              )
            }

          </Pie>

          <Tooltip />

        </PieChart>

      </ResponsiveContainer>
    );
  }

  return (

    <ResponsiveContainer
      width="100%"
      height={400}
    >

      <BarChart data={data}>

        <CartesianGrid
          strokeDasharray="3 3"
          stroke="#1F2937"
        />

        <XAxis dataKey="name" />

        <YAxis />

        <Tooltip />

        <Bar
          dataKey="value"
          fill="#6366F1"
          radius={[8, 8, 0, 0]}
        />

      </BarChart>

    </ResponsiveContainer>
  );
}