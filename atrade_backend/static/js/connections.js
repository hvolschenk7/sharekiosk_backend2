/* eslint no-undef: "off" */
(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define(['jquery'], factory(jQuery))
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory(jQuery)
  } else {
    root.connections = factory(jQuery)
  }
}(this, function ($) {
  'use strict'

  var connections = {

    // TODO: Replace this with socket connections to eliminate expensive continuous polling.
    updateRegistryConnectionStatus: function () {
      $.ajax({
        url: '/api/v1/registry/connection_status/',
        type: 'GET',

        success: function (data) {
          if (data['status'] !== registryStatus) {
            // Status changed, update everything
            registryStatusChange = data['modified']
            registryStatus = data['status']

            var icon = $('#registry_connection-icon')
            icon.removeClass('invisible').prop('title', utils.upperCase(registryStatus))
            if (registryStatus === utils.upperCase('online')) {
              icon.addClass('icon-record text-success')
            } else {
              icon.addClass('icon-warning text-warning')
            }
            icon.popover()
          }
          var time = moment(registryStatusChange).calendar()
          $('#registry_connection-status').removeClass('ml-3').text(time)
        },

        error: function (xhr, errmsg, err) {
          messages.error('Error checking registry status - ' + xhr.status + ': ' + err, false)
          clearInterval(registryStatusHandler)
        }
      }).then(function () {
        // Hide loading spinner and show the statcard and chart.
      })
    },
    setRegistryStatusHandler: function (handler) {
      registryStatusHandler = handler
    }
  }

  return connections
})); // eslint-disable-line semi

var registryStatusHandler = null
var registryStatus = 'online'
var registryStatusChange = 0
