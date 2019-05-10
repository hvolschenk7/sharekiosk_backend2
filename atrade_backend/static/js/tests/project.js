/*
WARNING: This is a special version of 'project.js' to be used for testing purposes only !!!
*/
$('.form-group').removeClass('row')

var csrftoken = utils.getCookie('csrftoken')

/**
 * Global configuration for all Javascript elements and libraries.
 */
$(function () {
  // Set CSRF token header for AJAX requests. See: https://docs.djangoproject.com/en/2.1/ref/csrf/#ajax
  $.ajaxSetup({
    beforeSend: function (xhr, settings) {
      if (!utils.csrfSafeMethod(settings.type) && !this.crossDomain) {
        xhr.setRequestHeader('X-CSRFToken', csrftoken)
      }
    }
  })

  // Specify century to use for two-digit dates.
  // See 'Parsing two digit years' section of http://momentjs.com/docs/#/parsing/string-format/
  moment.parseTwoDigitYear = function (yearString) {
    if (parseInt(yearString) <= 15) {
      return parseInt(yearString) + 2000
    } else {
      return parseInt(yearString) + 1900
    }
  }

  // Enable bootstrap popovers for all HTML tags that have the 'data-toggle="tooltip"' attribute.
  $(function () {
    $('[data-toggle="tooltip"]').tooltip()
  })

})
