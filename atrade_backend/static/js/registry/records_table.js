/* eslint no-undef: "off" */
(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define(['jquery'], factory(jQuery))
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory(jQuery)
  } else {
    root.recordsTable = factory(jQuery)
  }
}(this, function ($) {
  'use strict'

  var type = '' // Used to store the type of record being rendered.
  var recordsTable = {

    /**
     * Initialize the user interface for the registry table page.
     */
    initUI: function (tableType, token) {
      type = tableType.toLowerCase()
      let recordsTableElement = $('#records_table')
      // Use django-autocomplete-light's jQuery instance for registering the event listeners.
      // See: https://django-autocomplete-light.readthedocs.io/en/master/install.html?highlight=jquery#configuration
      // See: https://github.com/yourlabs/django-autocomplete-light/blob/af721ca54c75625d80b22007db70c93ca096b81c/src/dal/static/autocomplete_light/jquery.init.js
      let $selectElement = yl.jQuery('.modelselect2')

      // Listen for changes to the current select2 selection.
      $selectElement.on('select2:select', function (e) {
        let data = e.params.data
        if (data.id.length > 0) {
          recordsTable.updateTable(recordsTableElement, 'account_id=' + data.id)
        } else {
          // Shortcut to avoid expense request: without an account ID we won't be able to find the record.
          messages.error(
            'Cannot retrieve record. Client ' + data.text + 'does not yet have a registry ' +
            'account ID assigned.'
          )
          utils.showEmptyTableMessage(recordsTableElement)
        }
      })

      // Listen for events where user clears the current selection.
      $selectElement.on('select2:unselect', function (e) {
        // Retrieve all available records.
        recordsTable.updateTable(recordsTableElement, 'account_id=')
      })

      recordsTable.filterRecords($selectElement, recordsTableElement, token)
    },

    filterRecords: function ($selectElement, recordsTableElement, token) {
      /**
       * Pre-selects the relevant client if a filter is active in the current URL
       * @type {URLSearchParams}
       */
      let urlParams = new URLSearchParams(window.location.search)
      let accountID = urlParams.get('account_id')

      if (accountID !== null && accountID.length > 0) {
        // Filter contains account_id - update selection.
        let ajaxCall = $.ajax({
          url: '/clients/api/v1/client_name/' + accountID + '/',
          type: 'GET',
          headers: {'Authorization': 'Token ' + token}
        })

        ajaxCall.done(function (result) {
          let data = {
            'id': result.data.account_id,
            'text': result.data.name,
            'selected_text': result.data.name
          }
          let option = new Option(data.text, data.id, true, true)
          $('#id_account_id').append(option).trigger('change')

          // Manually trigger the `select2:select` event to notify other handlers.
          $selectElement.trigger({
            type: 'select2:select',
            params: {
              data: data
            }
          })
        })

        ajaxCall.fail(function (jqXHR, textStatus, errorThrown) {
          messages.error('Error populating client filter - ' + jqXHR.status + ': ' + errorThrown, false)
        })
      } else {
        // Show all records as soon as the page loads.
        recordsTable.updateTable(recordsTableElement)
      }
    },

    getURLParams: function (url) {
      /**
       * Remove 'account_id' from the url parameters if it is not defined.
       * @type {URLSearchParams}
       */
      let urlParams = new URLSearchParams(url)
      let accountID = urlParams.get('account_id')
      if (accountID === null || accountID.length === 0) {
        // No account ID available, clear filter.
        urlParams.delete('account_id')
      }
      return urlParams
    },

    /**
     * Perform AJAX call to dynamically update the registry table.
     *
     * @param $element - The jQuery object to append the table to. Will usually be an empty div.
     *
     * @param url {string}- Optional. A url containing the account_id of the client to retrieve the records for.
     *                      Will select all available records if omitted or an empty string.
     */
    updateTable: function ($element, url) {
      let $parentDiv = $element.parent('div')
      $element.addClass('d-none')
      utils.showSpinnerFor($parentDiv)

      let urlSuffix = ''
      if (typeof url !== 'undefined') {
        let urlParams = recordsTable.getURLParams(url)
        urlSuffix = urlParams.toString()

        if (urlSuffix.length > 0) {
          urlSuffix = '?' + urlSuffix
        }
      }

      let ajaxCall = $.ajax({
        url: '/registry/html/' + type + '/table/' + urlSuffix,
        type: 'POST',
        data: $('#filter-form').serialize()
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
        messages.error('Error retrieving records - ' + jqXHR.status + ': ' + errorThrown, false)
        utils.showEmptyTableMessage($element)
      })

      ajaxCall.always(function () {
        utils.hideSpinnerFor($parentDiv)
        $element.removeClass('d-none')
      })
    }
  }

  return recordsTable
})); // eslint-disable-line semi
