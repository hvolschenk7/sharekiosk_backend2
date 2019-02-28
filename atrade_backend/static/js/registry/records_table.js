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
        if (data.account_id !== null) {
          recordsTable.updateTable(recordsTableElement)
        } else {
          // Shortcut to avoid expense request: without an account ID we won't be able to find the record.
          messages.error(
            'Cannot retrieve record. Client ' + data.text + ' does not yet have a registry ' +
            'account ID assigned.'
          )
          utils.showEmptyTableMessage(recordsTableElement)
        }
      })

      // Listen for events where user clears the current selection.
      $selectElement.on('select2:unselect', function (e) {
        // Retrieve all available records.
        $('#id_client_uuid option[value!=""]').each(function () {
          $(this).remove()
        })
        recordsTable.updateTable(recordsTableElement)
      })

      recordsTable.filterRecords($selectElement, recordsTableElement, token)
    },

    filterRecords: function ($selectElement, recordsTableElement, token) {
      /**
       * Pre-selects the relevant client if a filter is active in the current URL
       * @type {URLSearchParams}
       */
      let urlParams = new URLSearchParams(window.location.search)
      let clientUUID = urlParams.get('client_uuid')

      if (clientUUID !== null && clientUUID.length > 0) {
        // Filter contains client UUID - update selection.
        let ajaxCall = $.ajax({
          url: '/clients/api/v1/client_name/' + clientUUID + '/',
          type: 'GET',
          headers: {'Authorization': 'Token ' + token}
        })

        ajaxCall.done(function (result) {
          let data = {
            'id': result.data.uuid,
            'account_id': result.data.account_id,
            'text': result.data.name,
            'selected_text': result.data.name
          }
          let option = new Option(data.text, data.id, true, true)
          // $('#id_client_uuid option[value=""]').removeAttr('selected') // Unselect default value
          $('#id_client_uuid').append(option) // Add and select new value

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
        recordsTable.updateTable(recordsTableElement)
      }
    },

    /**
     * Perform AJAX call to dynamically update the registry table.
     *
     * @param $element - The jQuery object to append the table to. Will usually be an empty div.
     *
     * @param url {string}- Optional. A url containing the UUID of the client to retrieve the records for.
     *                      Will select all available records if omitted or an empty string.
     */
    updateTable: function ($element) {
      let $parentDiv = $element.parent('div')
      $element.addClass('d-none')
      utils.showSpinnerFor($parentDiv)

      let ajaxCall = $.ajax({
        url: '/registry/html/' + type + '/table/',
        type: 'GET',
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
