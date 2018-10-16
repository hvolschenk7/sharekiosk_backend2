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

    /**
     * Initialize the user interface for the registry holdings page.
     */
    initUI: function () {
      let holdingsTableElement = $('#holdings_table')
      // Use django-autocomplete-light's jQuery instance for registering the event listeners.
      // See: https://django-autocomplete-light.readthedocs.io/en/master/install.html?highlight=jquery#configuration
      // See: https://github.com/yourlabs/django-autocomplete-light/blob/af721ca54c75625d80b22007db70c93ca096b81c/src/dal/static/autocomplete_light/jquery.init.js
      let $selectElement = yl.jQuery('.modelselect2')

      // Listen for changes to the current select2 selection.
      $selectElement.on('select2:select', function (e) {
        let data = e.params.data
        if (data.id.length > 0) {
          holdings.updateHoldingsTable(holdingsTableElement, data.id)
        } else {
          // Shortcut to avoid expense request: without an account ID we won't be able to find holdings.
          messages.error(
            'Cannot retrieve holdings. Client ' + data.text + 'does not yet have a registry ' +
            'account ID assigned.'
          )
          utils.showEmptyTableMessage(holdingsTableElement)
        }
      })

      // Listen for events where user clears the current selection.
      $selectElement.on('select2:unselect', function (e) {
        // Retrieve all available holdings.
        holdings.updateHoldingsTable(holdingsTableElement)
      })

      // Show all holdings as soon as the page loads.
      holdings.updateHoldingsTable(holdingsTableElement)
    },

    /**
     * Perform AJAX call to dynamically update the holdings table.
     *
     * @param $element - The jQuery object to append the table to. Will usually be an empty div.
     *
     * @param clientUUID {string}- Optional. The UUID of the client to retrieve the holdings for. Will select all
     * available holdings if omitted or an empty string.
     */
    updateHoldingsTable: function ($element, clientUUID) {
      let $parentDiv = $element.parent('div')
      $element.addClass('d-none')
      utils.showSpinnerFor($parentDiv)

      let uuidSuffix = ''
      if (typeof (clientUUID) === 'undefined') {
        clientUUID = ''
      }

      if (clientUUID.length > 0) {
        uuidSuffix += clientUUID + '/'
      }

      let ajaxCall = $.ajax({
        url: '/registry/html/holdings/table/' + uuidSuffix + window.location.search,
        type: 'GET'
      })

      ajaxCall.done(function (result) {
        if (result.success) {
          $element.html(result.data)
        } else {
          messages.error(result.message, false)
          utils.showEmptyTableMessage($element)
        }
      })

      ajaxCall.fail(function (jqXHR, textStatus, errorThrown) {
        messages.error('Error retrieving holdings - ' + jqXHR.status + ': ' + errorThrown, false)
        utils.showEmptyTableMessage($element)
      })

      ajaxCall.always(function () {
        utils.hideSpinnerFor($parentDiv)
        $element.removeClass('d-none')
      })
    }
  }

  return holdings
})); // eslint-disable-line semi
