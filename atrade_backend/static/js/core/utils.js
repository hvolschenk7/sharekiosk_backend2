/* eslint no-undef: "off" */
(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define(['jquery'], factory(jQuery))
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory(jQuery)
  } else {
    root.utils = factory(jQuery)
  }
}(this, function ($) {
  'use strict'

  var utils = {

    // using jQuery
    getCookie: function (name) {
      var cookieValue = null
      if (document.cookie && document.cookie !== '') {
        var cookies = document.cookie.split(';')
        for (var i = 0; i < cookies.length; i++) {
          var cookie = jQuery.trim(cookies[i])
          // Does this cookie string begin with the name we want?
          if (cookie.substring(0, name.length + 1) === (name + '=')) {
            cookieValue = decodeURIComponent(cookie.substring(name.length + 1))
            break
          }
        }
      }
      return cookieValue
    },

    csrfSafeMethod: function (method) {
      // these HTTP methods do not require CSRF protection
      return (/^(GET|HEAD|OPTIONS|TRACE)$/.test(method))
    },

    round: function (amt) {
      return Number(Math.round(amt + 'e2') + 'e-2')
    },

    floor: function (amt) {
      return Number(Math.floor(((amt + 'e2') * 100) / 100) + 'e-2')
    },

    thousandsSeparator: function (value, separator) {
      var s = separator || ','
      if (typeof value !== 'string') {
        value = value.toString()
      }
      if (utils.decimalPlaces(value) > 2) {
        value = parseFloat(value).toFixed(2)
      }
      value = value.replace(/\B(?=(\d{3})+(?!\d))/g, s)
      return value
    },

    formatAmount: function (amt) {
      if (amt === 0) {
        return amt
      }
      amt = Number(Math.floor(amt + 'e2') + 'e-2').toFixed(2)
      return utils.thousandsSeparator(amt)
    },

    decimalPlaces: function (num) {
      var match = ('' + num).match(/(?:\.(\d+))?(?:[eE]([+-]?\d+))?$/)
      if (!match) {
        return 0
      }
      return Math.max(
        0,
        // Number of digits right of decimal point.
        (match[1] ? match[1].length : 0) -
        // Adjust for scientific notation.
        (match[2] ? +match[2] : 0))
    },

    upperCase: function (string) {
      return string.charAt(0).toUpperCase() + string.slice(1)
    },

    showEmptyTableMessage: function (element, message) {
      if (typeof message === 'undefined') {
        message = 'No data to display'
      }
      element.html('<div class="text-primary text-center">' + message + '</div>')
    },

    showSpinnerFor: function (element) {
      element.html(
        '<div class="spinner-container h-100 d-flex justify-content-center">' +
        '<div class="spinner align-self-center"></div></div>'
      )
    },
  }

  return utils
})); // eslint-disable-line semi
