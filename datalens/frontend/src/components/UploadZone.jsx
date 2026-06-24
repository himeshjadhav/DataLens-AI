import { useDropzone } from "react-dropzone"

export default function UploadZone({ onFileUpload }) {

  const onDrop = (acceptedFiles) => {

    if (acceptedFiles.length > 0) {

      onFileUpload(acceptedFiles[0])
    }
  }

  const {
    getRootProps,
    getInputProps,
    isDragActive
  } = useDropzone({
    onDrop,
    multiple: false
  })

  return (
    <div
      {...getRootProps()}
      className="
        border-2 border-dashed border-indigo-500
        rounded-2xl p-8 text-center
        cursor-pointer
        bg-[#101a35]
        hover:bg-[#16213e]
        transition
      "
    >

      <input {...getInputProps()} />

      {
        isDragActive
          ? (
            <p className="text-indigo-300">
              Drop dataset here...
            </p>
          )
          : (
            <p className="text-gray-300">
              Drag & drop dataset here, or click to upload
            </p>
          )
      }

    </div>
  )
}