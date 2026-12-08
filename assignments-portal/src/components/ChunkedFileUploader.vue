<script>
import { FileUploader } from 'frappe-ui'
import { uploadInChunks } from '../utils'

export default {
  name: 'ChunkedFileUploader',
  extends: FileUploader,
  methods: {
    async uploadFile(file) {
      this.error = null
      this.uploaded = 0
      this.total = file.size
      this.uploading = true
      try {
        const uploadedFile = await uploadInChunks(
          file,
          this.uploadArgs.upload_endpoint,
          (loaded) => (this.uploaded = loaded)
        )
        this.finishedUploading = true
        this.$emit('success', uploadedFile)
      } catch (error) {
        this.error = error.message
        this.$emit('failure', error)
      } finally {
        this.uploading = false
      }
    },
  },
}
</script>
