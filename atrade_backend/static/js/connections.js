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

    /**
     * Check the status of the connection to the 4AX registry.
     */
    updateRegistryConnectionStatus: function () {
      let ajaxCall = $.ajax({
        url: '/registry/api/v1/connection_status/',
        type: 'GET'
      })

      ajaxCall.done(function (data) {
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
      })

      ajaxCall.fail(function (xhr, errmsg, err) {
        messages.error('Error checking registry status - ' + xhr.status + ': ' + err, false)
        // Stop polling after the first AJAX failure.
        clearInterval(registryStatusHandler)
      })
    },

    // Clumsy way of setting a specific interval handler that can be used in this module.
    // TODO: find a better way for dealing with interval handlers on a per-module basis.
    setRegistryStatusHandler: function (handler) {
      registryStatusHandler = handler
    }
  }

  return connections
})); // eslint-disable-line semi

var registryStatusHandler = null
var registryStatus = 'online'
var registryStatusChange = 0
