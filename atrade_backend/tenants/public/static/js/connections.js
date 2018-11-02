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
      let $iconElement = $('#registry_connection-icon')
      let $statusElement = $('#registry_connection-status')

      let ajaxCall = $.ajax({
        url: '/registry/api/v1/connection_status/',
        type: 'GET'
      })

      ajaxCall.done(function (data) {
        if (data['status'] !== registryStatus) {
          // Status changed, update everything
          registryStatusChange = data['modified']
          registryStatus = data['status']

          $iconElement.attr('data-original-title', utils.upperCase(registryStatus))

          if (registryStatus === 'online') {
            $iconElement.removeClass('icon-warning text-warning')
            $iconElement.addClass('icon-controller-record text-success')
          } else {
            $iconElement.removeClass('icon-controller-record text-success')
            $iconElement.addClass('icon-warning text-warning')
          }
          $iconElement.popover()
        }
        let time = moment(registryStatusChange).calendar()
        $statusElement.text(time)
      })

      ajaxCall.fail(function (xhr, errmsg, err) {
        if (xhr.status !== 403) { // Mute permission denied errors for status checks
          messages.error('Error checking registry status - ' + xhr.status + ': ' + err, false)
        }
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

var registryStatusHandler
var registryStatus
var registryStatusChange
