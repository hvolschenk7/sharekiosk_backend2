/* eslint no-undef: "off" */
(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define(['jquery'], factory(jQuery))
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory(jQuery)
  } else {
    root.clientFilteredTable = factory(jQuery)
  }
}(this, function ($) {
  'use strict'

  var clientFilteredTable = {

    filterClient: function ($selectElement, filteredTableElement, token) {
      /**
       * Pre-selects the relevant client if a filter is active in the current URL
       * @type {URLSearchParams}
       */
      let urlParams = new URLSearchParams(window.location.search)
      let clientUUID = urlParams.get('client_uuid')
      let status = urlParams.getAll('status')
      let security = urlParams.getAll('security')

      if (clientUUID !== null && clientUUID.length > 0) {
        // Filter contains client UUID - update selection.
        let ajaxCall = $.ajax({
          url: '/clients/api/v2/client_name/' + clientUUID + '/',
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
      }
      if (status !== null) {
        for (var i = 0; i < status.length; i++) {
          $('#id_status option[value=' + status[i] + ']').attr('selected', 'selected')
        }
        $('#id_status').change()
      }

      $.when(filteredTable.updateTable(filteredTableElement)).done(function () {
        // Initialize event handlers for modal dialogs
        $('#confirmation-modal').on('show.bs.modal', confirmationDialog.initActionConfirmationModal)
      })
    }
  }

  return clientFilteredTable
})); // eslint-disable-line semi
