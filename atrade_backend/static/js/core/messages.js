/* eslint no-undef: "off" */
(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define(['jquery'], factory(jQuery))
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory(jQuery)
  } else {
    root.messages = factory(jQuery)
  }
}(this, function ($) {
  'use strict'

  var messages = {

    addMessage: function (level, message, overwrite) {
      if (typeof overwrite === 'undefined') {
        overwrite = false
      }

      let messageHTML =
        '<div class="alert alert-' + level + ' alert-dismissible fade show" role="alert">' +
        message + '<button type="button" class="close" data-dismiss="alert" aria-label="Close">' +
        '<span aria-hidden="true">&times;</span></button></div>'

      if (overwrite === true) {
        $('#messages').html(
          messageHTML
        )
      } else {
        $('#messages').append(
          messageHTML
        )
      }
    },

    info: function (message, overwrite) {
      messages.addMessage('info', message, overwrite)
    },

    success: function (message, overwrite) {
      messages.addMessage('success', message, overwrite)
    },

    warning: function (message, overwrite) {
      messages.addMessage('warning', message, overwrite)
    },

    error: function (message, overwrite) {
      messages.addMessage('error', message, overwrite)
    }
  }

  return messages
})); // eslint-disable-line semi
