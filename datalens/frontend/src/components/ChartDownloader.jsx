import html2canvas from "html2canvas"

export default function ChartDownloader({ chartRef }) {

  const downloadChart = async () => {

    if (!chartRef.current) return

    const canvas = await html2canvas(chartRef.current)

    const link = document.createElement("a")

    link.download = "chart.png"

    link.href = canvas.toDataURL()

    link.click()
  }

  return (
    <button
      onClick={downloadChart}
      className="bg-green-500 hover:bg-green-600 text-white px-4 py-2 rounded-xl transition"
    >
      Download Chart PNG
    </button>
  )
}