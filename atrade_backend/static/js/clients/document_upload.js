
var timeoutID

function hideProgressbar() {
    $("#upload-progress").addClass('invisible')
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

function configureFileUploadWidget() {

  if(undefined != $("#document-list-form").data('blueimp-fileupload') ){
    console.log("Resetting file upload plugin...")
    $("#document-list-form").fileupload('destroy');
  }
  $("#document-list-form").fileupload({
    dataType: 'json',
    dropZone: $('#upload-dropzone'),
    sequentialUploads: true,
    //singleFileUploads: false,
    //fileInput: target,

    //add: function (e, data) {
      //data.process().done(function () {
     //     $("#upload-progress").removeClass("invisible")
    //      data.submit()
      //})
    //},

    start: function (e) {  /* 2. WHEN THE UPLOADING PROCESS STARTS, SHOW THE MODAL */
      $("#upload-progress").removeClass('invisible')
    },
    stop: function (e) {  /* 3. WHEN THE UPLOADING PROCESS FINALIZE, HIDE THE MODAL */
      timeoutID = window.setTimeout(hideProgressbar, 800)
      configureFileUploadWidget()
    },

    progressall: function (e, data) {
      var progress = parseInt(data.loaded / data.total * 100, 10);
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
//        $("#document-list-form_table tr:last").before(data.result.data)
        $("#document-list-form").html(data.result.data)
        messages.success(data.result.message, true)
      } else {
        messages.error(data.result.message + ': ' + JSON.stringify(data.result.data), true)
      }
    },

//    always: function (e, data) {
//      //$('body').addClass('loaded')
//      var overallProgress = $('#document-list-form').fileupload('progress');
//
//      if (overallProgress.loaded === overallProgress.total) {
//        timeoutID = window.setTimeout(hideProgressbar, 800)
//        configureFileUploadWidget()
//      }
//    }
  }).prop('disabled', !$.support.fileInput).parent().addClass($.support.fileInput ? undefined : 'disabled')
}

// using jQuery
function getCookie(name) {
    var cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        var cookies = document.cookie.split(';');
        for (var i = 0; i < cookies.length; i++) {
            var cookie = jQuery.trim(cookies[i]);
            // Does this cookie string begin with the name we want?
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

function csrfSafeMethod(method) {
    // these HTTP methods do not require CSRF protection
    return (/^(GET|HEAD|OPTIONS|TRACE)$/.test(method));
}

var csrftoken = getCookie('csrftoken');

$(document).ready(function() {

    $.ajaxSetup({
        beforeSend: function(xhr, settings) {
            if (!csrfSafeMethod(settings.type) && !this.crossDomain) {
                xhr.setRequestHeader("X-CSRFToken", csrftoken);
            }
        }
    });

  configureFileUploadWidget()

  // Disable default drag and drop behaviour to enable file upload dropzone
  // see: https://github.com/blueimp/jQuery-File-Upload/wiki/Options#general-options
  $(document).bind('drop dragover', function (e) {
    e.preventDefault();
  })

})

// Submit post on submit
$('#document-list-form').on('submit', function(event){
    $('body').removeClass('loaded')
    event.preventDefault();

    $.ajax({
        url : window.location.pathname, // the endpoint
        type : "POST", // http method
        data : $(this).serialize(), // data sent with the post request
        dataType: "json",

        // handle a successful response
        success : function(json) {
            if (json.success) {
                $("#document-list-form").html(json.data)
                messages.success(json.message, true)
            } else {
               messages.error(json.message + ': ' + JSON.stringify(json.data), true)
            }
        },

        // handle a non-successful response
        error : function(xhr,errmsg,err) {
            messages.error(xhr.status + ': ' + err, true)
        },

    }).then(function() {
      $('body').addClass('loaded')
      configureFileUploadWidget()
    })
})
