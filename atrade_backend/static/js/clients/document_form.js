/* eslint no-undef: "off" */

var timeoutID

function hideProgressbar () {
  $('#upload-progress').addClass('invisible')
  $('#upload-progress .progress-bar').css(
    'width',
    '0%'
  )
  $('#upload-progress .progress-bar').attr(
    'aria-valuenow',
    0
  )
  window.clearTimeout(timeoutID)
}

function configureFileUploadWidget () {
  if (undefined !== $('#document-list-form').data('blueimp-fileupload')) {
    $('#document-list-form').fileupload('destroy')
  }

  $('#document-list-form').fileupload({
    dataType: 'json',
    dropZone: $('#upload-dropzone'),
    sequentialUploads: true,

    start: function (e) {
      $('#upload-progress').removeClass('invisible')
    },

    stop: function (e) {
      timeoutID = window.setTimeout(hideProgressbar, 800)
      configureFileUploadWidget()
    },

    progressall: function (e, data) {
      var progress = parseInt(data.loaded / data.total * 100, 10)
      $('#upload-progress .progress-bar').css(
        'width',
        progress + '%'
      )
      $('#upload-progress .progress-bar').attr(
        'aria-valuenow',
        progress
      )
    },

    done: function (e, data) {
      if (data.result.success) {
        $('#document-list-form_table').html(data.result.data)
        messages.success(data.result.message, true)
      } else {
        messages.error(data.result.message + ': ' + JSON.stringify(data.result.data), true)
      }
    }
  }).prop('disabled', !$.support.fileInput).parent().addClass($.support.fileInput ? undefined : 'disabled')
}

$(document).ready(function () {
  configureFileUploadWidget()

  // Disable default drag and drop behaviour to enable file upload dropzone
  // see: https://github.com/blueimp/jQuery-File-Upload/wiki/Options#general-options
  $(document).bind('drop dragover', function (e) {
    e.preventDefault()
  })
})

// Submit post on submit
// $('#document-list-form').on('submit', function (event) {
//   $('body').removeClass('loaded')
//   event.preventDefault()
//
//   $.ajax({
//     url: window.location.pathname, // the endpoint
//     type: 'POST', // http method
//     data: $(this).serialize(), // data sent with the post request
//     dataType: 'json',
//
//     // handle a successful response
//     success: function (json) {
//       if (json.success) {
//         $('#document-list-form').html(json.data)
//         messages.success(json.message, true)
//       } else {
//         messages.error(json.message + ': ' + JSON.stringify(json.data), true)
//       }
//     },
//
//     // handle a non-successful response
//     error: function (xhr, errmsg, err) {
//       messages.error(xhr.status + ': ' + err, false)
//     }
//
//   }).then(function () {
//     $('body').addClass('loaded')
//     configureFileUploadWidget()
//   })
// })
