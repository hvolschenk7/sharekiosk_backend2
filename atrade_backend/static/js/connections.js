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

  // TODO: Remove duplication of connection checks (DRY)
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
    },

    /**
     * Check the status of the connection to the 4AX market data server.
     */
    updateMarketDataConnectionStatus: function () {
      let $iconElement = $('#mds_connection-icon')
      let $statusElement = $('#mds_connection-status')

      let ajaxCall = $.ajax({
        url: '/market/api/v1/mds_connection_status/',
        type: 'GET'
      })

      ajaxCall.done(function (data) {
        if (data['status'] !== mdsStatus) {
          // Status changed, update everything
          mdsStatusChange = data['modified']
          mdsStatus = data['status']

          $iconElement.attr('data-original-title', utils.upperCase(mdsStatus))

          if (mdsStatus === 'online') {
            $iconElement.removeClass('icon-warning text-warning')
            $iconElement.addClass('icon-controller-record text-success')
          } else {
            $iconElement.removeClass('icon-controller-record text-success')
            $iconElement.addClass('icon-warning text-warning')
          }
          $iconElement.popover()
        }
        let time = moment(mdsStatusChange).calendar()
        $statusElement.text(time)
      })

      ajaxCall.fail(function (xhr, errmsg, err) {
        if (xhr.status !== 403) { // Mute permission denied errors for status checks
          messages.error('Error checking market data system status - ' + xhr.status + ': ' + err, false)
        }
        // Stop polling after the first AJAX failure.
        clearInterval(mdsStatusHandler)
      })
    },

    setMarketDataStatusHandler: function (handler) {
      mdsStatusHandler = handler
    },

    /**
     * Check the status of the connection to the 4AX order management server.
     */
    updateOrderManagementConnectionStatus: function () {
      let $iconElement = $('#oms_connection-icon')
      let $statusElement = $('#oms_connection-status')

      let ajaxCall = $.ajax({
        url: '/market/api/v1/oms_connection_status/',
        type: 'GET'
      })

      ajaxCall.done(function (data) {
        if (data['status'] !== omsStatus) {
          // Status changed, update everything
          omsStatusChange = data['modified']
          omsStatus = data['status']

          $iconElement.attr('data-original-title', utils.upperCase(omsStatus))

          if (omsStatus === 'online') {
            $iconElement.removeClass('icon-warning text-warning')
            $iconElement.addClass('icon-controller-record text-success')
          } else {
            $iconElement.removeClass('icon-controller-record text-success')
            $iconElement.addClass('icon-warning text-warning')
          }
          $iconElement.popover()
        }
        let time = moment(omsStatusChange).calendar()
        $statusElement.text(time)
      })

      ajaxCall.fail(function (xhr, errmsg, err) {
        if (xhr.status !== 403) { // Mute permission denied errors for status checks
          messages.error('Error checking order management system status - ' + xhr.status + ': ' + err, false)
        }
        // Stop polling after the first AJAX failure.
        clearInterval(omsStatusHandler)
      })
    },

    setOrderManagementStatusHandler: function (handler) {
      omsStatusHandler = handler
    },

    /**
     * Check the status of the connection to the 4AX order management server.
     */
    updateMarketStatus: function () {
      let $statusElement = $('#market_status')

      let ajaxCall = $.ajax({
        url: '/market/api/v1/status/',
        type: 'GET'
      })

      ajaxCall.done(function (data) {
        if (data['data']['status'] !== marketStatus) {
          marketStatus = data['data']['status']

          if (marketStatus === 'open') {
            $statusElement.removeClass('badge-warning badge-danger')
            $statusElement.addClass('badge-success')
          } else if (marketStatus === 'caution') {
            $statusElement.removeClass('badge-success badge-danger')
            $statusElement.addClass('badge-warning')
          } else {
            $statusElement.removeClass('badge-success badge-warning')
            $statusElement.addClass('badge-danger')
          }
          $statusElement.text('Market ' + marketStatus)
          $statusElement.attr('data-original-title', data['message'])
        }
      })

      ajaxCall.fail(function (xhr, errmsg, err) {
        if (xhr.status !== 403) { // Mute permission denied errors for status checks
          messages.error('Error checking market status - ' + xhr.status + ': ' + err, false)
        }
        // Stop polling after the first AJAX failure.
        clearInterval(marketStatusHandler)
      })
    },

    setMarketStatusHandler: function (handler) {
      marketStatusHandler = handler
    }
  }

  return connections
})); // eslint-disable-line semi

var registryStatusHandler
var registryStatus
var registryStatusChange

var mdsStatusHandler
var mdsStatus
var mdsStatusChange

var omsStatusHandler
var omsStatus
var omsStatusChange

var marketStatusHandler
var marketStatus
