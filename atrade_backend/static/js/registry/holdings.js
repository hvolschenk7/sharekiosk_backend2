/* eslint no-undef: "off" */
(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define(['jquery'], factory(jQuery))
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory(jQuery)
  } else {
    root.holdings = factory(jQuery)
  }
}(this, function ($) {
  'use strict'

  var holdings = {

    initUI: function () {
      let holdingsTableElement = $('#holdings_table')
      // Use django-autocomplete-light's jQuery instance for registering the event listeners.
      // See: https://django-autocomplete-light.readthedocs.io/en/master/install.html?highlight=jquery#configuration
      // See: https://github.com/yourlabs/django-autocomplete-light/blob/af721ca54c75625d80b22007db70c93ca096b81c/src/dal/static/autocomplete_light/jquery.init.js
      let selectElement = yl.jQuery('.modelselect2')

      selectElement.on('select2:select', function (e) {
        let data = e.params.data
        if (data.id.length > 0) {
          holdings.updateHoldingsTable(holdingsTableElement, data.id)
        } else {
          messages.error(
            'Cannot retrieve holdings. Client ' + data.text + 'does not yet have a registry ' +
            'account ID assigned.'
          )
          utils.showEmptyTableMessage(holdingsTableElement)
        }
      })

      selectElement.on('select2:unselect', function (e) {
        holdings.updateHoldingsTable(holdingsTableElement)
      })

      holdings.updateHoldingsTable(holdingsTableElement)
    },

    updateHoldingsTable: function (element, clientUUID) {
      utils.showSpinnerFor(element)

      let uuidSuffix = ''
      if (typeof (clientUUID) === 'undefined') {
        clientUUID = ''
      }

      if (clientUUID.length > 0) {
        uuidSuffix += clientUUID + '/'
      }

      let ajaxCall = $.ajax({
        url: '/registry/html/holdings/table/' + uuidSuffix,
        type: 'GET'
      })

      ajaxCall.done(function (result) {
        if (result.success) {
          element.html(result.data)
        } else {
          messages.error(result.message, true)
          utils.showEmptyTableMessage(element)
        }
      })

      ajaxCall.fail(function (jqXHR, textStatus, errorThrown) {
        messages.error('Error retrieving holdings - ' + jqXHR.status + ': ' + errorThrown, false)
        utils.showEmptyTableMessage(element)
      })
    }
  }

  return holdings
})); // eslint-disable-line semi
