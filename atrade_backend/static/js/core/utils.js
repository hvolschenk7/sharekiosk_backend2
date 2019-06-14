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

    /**
     * Enable CSRF protection for AJAX calls.
     *
     * See: https://docs.djangoproject.com/en/2.1/ref/csrf/#ajax
     */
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

    /**
     * Round the float to two decimal places.
     * @param amt {float} - The number to round.
     * @returns {number} - amt, rounded to two decimal places.
     */
    round: function (amt) {
      return Number(Math.round(amt + 'e2') + 'e-2')
    },

    /**
     * Floor function for rounding numbers to two decimal places. Same as round but will always round down.
     * @param amt {float} - The number to round.
     * @returns {number} - amd, rounded down to two decimal places.
     */
    floor: function (amt) {
      return Number(Math.floor(((amt + 'e2') * 100) / 100) + 'e-2')
    },

    /**
     * Adds thousands separators to a string representing some number.
     * @param value - A string or number to add the separators to.
     * @param separator - The separator character to use. Defaults to ','.
     * @returns {*} - The value in the format xxx,xxx,xxx.xx
     */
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

    /**
     * Convenience method for formatting amounts.
     * @param amt {number} - The amount to format.
     * @returns {*} - The amount rounded down to two decimal places, with thousands separator added, in the
     * format xxx,xxx,xxx.xx.
     */
    formatAmount: function (amt) {
      if (amt === 0) {
        return amt
      }
      amt = Number(Math.floor(amt + 'e2') + 'e-2').toFixed(2)
      return utils.thousandsSeparator(amt)
    },

    /**
     * Counts the number of decimal places that the number has.
     * @param num - The number to count the decimal places for.
     * @returns {number} - The number of decimal places (e.g. xxx.xxx would return 3).
     */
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

    /**
     * Converts the first character of a string to uppercase.
     * @param string - The string to convert.
     * @returns {string} - string with the first character converted to uppercase.
     */
    upperCase: function (string) {
      return string.charAt(0).toUpperCase() + string.slice(1)
    },

    /**
     * Can be used to allow django-tables2 to simulate the output of charts.js when the dataset is empty: will
     * display 'No data to display' instead of rendering the usual table HTML fragment.
     *
     * See: 'utils.registerNoDataHandler'.
     *
     * @param $element - The jQuery object that the table is linked to. Will usually be an empty div used as the table
     * container.
     *
     * @param message - The message to display. Defaults to 'No data to display'.
     */
    showEmptyTableMessage: function ($element, message) {
      if (typeof message === 'undefined') {
        message = 'No data to display'
      }
      $element.html('<div class="text-primary text-center">' + message + '</div>')
    },

    /**
     * Add placeholder message in case no data is available for the chart.
     */
    registerNoDataHandler: function () {
      Chart.plugins.register({
        afterDraw: function (chart) {
          if (chart.data.datasets.length === 1 && chart.data.datasets[0].data[0] === 0) {
            // No data is present
            var ctx = chart.chart.ctx
            var width = chart.chart.width
            var height = chart.chart.height
            chart.clear()

            ctx.save()
            ctx.textAlign = 'center'
            ctx.textBaseline = 'middle'
            ctx.fillText('No data to display', width / 2, height / 2)
            ctx.restore()
          }
        }
      })
    },

    /**
     * Can be used to show a spinner icon while an HTML fragment is being retrieved from the Django application.
     *
     * @param $element {jQuery} - The jQuery element object that the icon should be displayed in - usually an empty div.
     * @param pos {string} - Optional. 'left' or 'right' depending on if the spinner should be shown to the left or
     * right of $element. Omitting this parameter will cause the spinner to appear below $element (default)
     */
    showSpinnerFor: function ($element, pos) {
      let $spinner = $element.find('.spinner-container')
      if ($spinner.length > 0) {
        // Spinner was added before, just show it again.
        $spinner.removeClass('d-none').addClass('d-flex')
        return
      }

      if (typeof pos === 'undefined') {
        // Spinner displayed below $element
        $element.prepend(
          '<div class="spinner-container h-100 d-flex justify-content-center">' +
          '<div class="spinner align-self-center"></div></div>'
        )
      } else if (pos === 'left') {
        // Add a new spinner to the left of $element.
        $element.before(
          '<div class="spinner-container spinner float-left mr-1"></div>'
        )
      } else if (pos === 'right') {
        $element.after(
          '<div class="spinner-container spinner float-right ml-1"></div>'
        )
      } else {
        throw new Error('Unknown value provided for \'pos\'; should be either \'left\' or \'right\'.')
      }
    },

    /**
     * Hide a spinner that was previously attached to an element, either as a sibling or a child.
     * @param $element {jQuery} - The element that the spinner is attached to.
     */
    hideSpinnerFor: function ($element) {
      $element.parent().find('.spinner-container').addClass('d-none').removeClass('d-flex')
    },

    // The Django date inputs use MM/DD/YYYY, but we use DD/MM/YYYY internally.
    // This function converts the dates.
    convertDate: function (date) {
      const [m, d, y] = date.split('/')
      return `${d}-${m}-${y}`
    }
  }

  return utils
})); // eslint-disable-line semi
