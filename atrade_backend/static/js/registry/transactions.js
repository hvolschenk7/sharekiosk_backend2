/* eslint no-undef: "off" */
(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define(['jquery'], factory(jQuery))
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory(jQuery)
  } else {
    root.transactions = factory(jQuery)
  }
}(this, function ($) {
  'use strict'

  var transactions = {

    /**
     * Initialize the user interface for the registry transactions page.
     */
    initUI: function () {
      let transactionsTableElement = $('#transactions_table')
      // Use django-autocomplete-light's jQuery instance for registering the event listeners.
      // See: https://django-autocomplete-light.readthedocs.io/en/master/install.html?highlight=jquery#configuration
      // See: https://github.com/yourlabs/django-autocomplete-light/blob/af721ca54c75625d80b22007db70c93ca096b81c/src/dal/static/autocomplete_light/jquery.init.js
      let $selectElement = yl.jQuery('.modelselect2')

      // Listen for changes to the current select2 selection.
      $selectElement.on('select2:select', function (e) {
        let data = e.params.data
        if (data.id.length > 0) {
          transactions.updateTransactionsTable(transactionsTableElement, data.id)
        } else {
          // Shortcut to avoid expense request: without an account ID we won't be able to find transactions.
          messages.error(
            'Cannot retrieve transactions. Client ' + data.text + 'does not yet have a registry ' +
            'account ID assigned.'
          )
          utils.showEmptyTableMessage(transactionsTableElement)
        }
      })

      // Listen for events where user clears the current selection.
      $selectElement.on('select2:unselect', function (e) {
        // Retrieve all available transactions.
        transactions.updateTransactionsTable(transactionsTableElement)
      })

      // Show all transactions as soon as the page loads.
      transactions.updateTransactionsTable(transactionsTableElement)
    },

    /**
     * Perform AJAX call to dynamically update the transactions table.
     *
     * @param $element - The jQuery object to append the table to. Will usually be an empty div.
     *
     * @param clientUUID {string}- Optional. The UUID of the client to retrieve the transactions for. Will select all
     * available transactions if omitted or an empty string.
     */
    updateTransactionsTable: function ($element, clientUUID) {
      utils.showSpinnerFor($element)

      let uuidSuffix = ''
      if (typeof (clientUUID) === 'undefined') {
        clientUUID = ''
      }

      if (clientUUID.length > 0) {
        uuidSuffix += clientUUID + '/'
      }

      let ajaxCall = $.ajax({
        url: '/registry/html/transactions/table/' + uuidSuffix + window.location.search,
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
        messages.error('Error retrieving transactions - ' + jqXHR.status + ': ' + errorThrown, false)
        utils.showEmptyTableMessage($element)
      })
    }
  }

  return transactions
})); // eslint-disable-line semi
