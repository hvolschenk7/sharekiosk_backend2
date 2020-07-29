/* eslint no-undef: "off" */

var timeoutID

/**
 * Hide the progress bar after a brief delay.
 */
function hideProgressbar () {
  $('#upload-progress').addClass('invisible')
  let $uploadProgressbar = $('#upload-progress .progress-bar')

  $uploadProgressbar.css(
    'width',
    '0%'
  )

  $uploadProgressbar.attr(
    'aria-valuenow',
    0
  )

  window.clearTimeout(timeoutID)
}

/**
 * Configure the file upload widget - mainly involves responding to the widget state (e.g. start, stop, progress, etc.)
 */
function configureFileUploadWidget () {
  let $documentListForm = $('#document-list-form')

  if (undefined !== $documentListForm.data('blueimp-fileupload')) {
    $documentListForm.fileupload('destroy')
  }

  $documentListForm.fileupload({
    dataType: 'json',
    dropZone: $('#upload-dropzone'),
    sequentialUploads: true,

    start: function (e) {
      // Show upload progress bar.
      $('#upload-progress').removeClass('invisible')
    },

    stop: function (e) {
      // Hide progress bar after brief delay.
      timeoutID = window.setTimeout(hideProgressbar, 800)
      configureFileUploadWidget()
    },

    // Update file upload progress.
    progressall: function (e, data) {
      let progress = parseInt(data.loaded / data.total * 100, 10)

      let $uploadProgressbar = $('#upload-progress .progress-bar')
      $uploadProgressbar.css(
        'width',
        progress + '%'
      )

      $uploadProgressbar.attr(
        'aria-valuenow',
        progress
      )
    },

    // Render table and show upload results.
    done: function (e, data) {
      if (data.result.success) {
        // Extract the document table from the result
        const form = data.result.data.trim();
        const table = $(form).find('#document-list-form_table')[0];

        // Replace the current table with the new table
        $('#document-list-form_table').html(table)

        messages.success(data.result.message, true)
      } else {
        messages.error(data.result.message + ': ' + JSON.stringify(data.result.data), true)
      }
    }
  }).prop('disabled', !$.support.fileInput).parent().addClass($.support.fileInput ? undefined : 'disabled')
}

// Alias for $(document).ready()
$(function () {
  // Configure the file upload widget as soon as the page loads.
  configureFileUploadWidget()

  // Disable default drag and drop behaviour to enable file upload dropzone
  // see: https://github.com/blueimp/jQuery-File-Upload/wiki/Options#general-options
  $(document).bind('drop dragover', function (e) {
    e.preventDefault()
  })
})
