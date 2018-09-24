/* eslint no-undef: "off" */
(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define(['jquery'], factory(jQuery))
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory(jQuery)
  } else {
    root.dashboardOverview = factory(jQuery)
  }
}(this, function ($) {
  'use strict'

  var dashboardOverview = {

    initDashboard: function (clientType) {
      /**
       * Initialize all metrics on dashboard
       */
      dashboardOverview.registerNoDataHandler()
      dashboardOverview.initStats('client_stats', 90)
      dashboardOverview.initStats('client_stats', 90, 'signup_stats', true)
      dashboardOverview.initDoughnutChart('fica_chart')
      dashboardOverview.initDoughnutChart('client_group_chart')
    },

    registerNoDataHandler: function () {
      /**
       * Add placeholder message in case no data is available for the chart.
       */
      Chart.plugins.register({
        afterDraw: function (chart) {
          if (chart.data.datasets.length === 1 && chart.data.datasets[0].data[0] === 0) {
            // No data is present
            var ctx = chart.chart.ctx
            var width = chart.chart.width
            var height = chart.chart.height
            chart.clear()

            ctx.save()
            ctx.textAlign = 'center'
            ctx.textBaseline = 'middle'
            ctx.fillText('No data to display', width / 2, height / 2)
            ctx.restore()
          }
        }
      })
    },

    initStats: function (targetURL, periodDays, targetID, compare) {
      /**
       * Ajax call for retrieving and rendering statcards that contain chart information.
       *
       * @param   {string}    targetURL   The target view name for retrieving the statcard data.
       * @param   {int}       periodDays  The number of preceding days to retrieve stats for.
       * @param   {string}    targetID    The id of the HTML element containing the dashboard-statcard class
       * @param   {boolean}   compare     'true' if stats should be compared with the previous period.
       */
      if (typeof targetID === 'undefined') {
        // Fall back to using url target as the element target
        targetID = targetURL
      }

      var target = $('#' + targetID)
      var url = '/dashboards/' + targetURL + '/' + periodDays + '/'
      if (compare === true) {
        url += 'compare/'
      }

      $.ajax({
        url: url,
        type: 'GET',

        success: function (data) {
          // Format change percentage and indicator.
          var change = data['change']
          var changeIndicator = '<small class="pl-3 delta-indicator delta-'
          if (change > 0) {
            changeIndicator += 'positive'
          } else {
            changeIndicator += 'negative'
          }
          changeIndicator += '">' + utils.formatAmount(change) + '%</small>'

          target.find('h3').append('<span>' + data['count'] + '</span>' + changeIndicator)

          var ctx = target.find('canvas').get(0).getContext('2d')
          var datasets = data['datasets']
          for (var i = 0; i < datasets.length; i++) {
            datasets[i].borderColor = 'rgba(255,255,255,.65)'
            datasets[i].pointRadius = 0
            datasets[i].backgroundColor = 'rgb(105,155,216)'
          }

          new Chart(ctx, { // eslint-disable-line no-new
            type: 'line',
            data: {
              labels: data['labels'],
              datasets: datasets
            },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              tooltips: {
                enabled: false
              },
              legend: {
                display: false
              },
              scales: {
                xAxes: [{
                  display: false
                }],
                yAxes: [{
                  display: false
                }]
              },
              animation: {
                animateScale: true,
                animateRotate: true
              }
            }
          })
        },

        error: function (xhr, errmsg, err) {
          messages.error('Error getting ' + targetID + ' stats - ' + xhr.status + ': ' + err, false)
        }
      }).then(function () {
        // Hide loading spinner and show the statcard and chart.
        target.children(':first').removeClass('d-flex').addClass('d-none')
        target.children('.invisible').removeClass('invisible')
      })
    },

    initDoughnutChart: function (targetURL, targetID) {
      /**
       * Ajax call for retrieving and rendering doughnut charts.
       *
       * @param   {string}    targetURL   The target view name for retrieving the chart data.
       * @param   {string}    targetID    The id of the HTML div element that the chart should be rendered in.
       */
      if (typeof targetID === 'undefined') {
        // Fall back to using url target as the element target
        targetID = targetURL
      }

      var target = $('#' + targetID)
      var url = '/dashboards/' + targetURL + '/'

      $.ajax({
        url: url,
        type: 'GET',

        success: function (data) {
          var scheme = new ColorScheme
          scheme.from_hex('3e6ea9') // Start the scheme
            .scheme('analogic')
            .variation('light')

          var colors = scheme.colors()
          var chartColours = []

          for (var i = 0; i < data.datasets.length; i++) {
            chartColours = []
            for (var j = 0; j < data.datasets[i].data.length; j++) {
              chartColours.push('#' + colors[Math.min(j, colors.length - 1)])
              data.datasets[i].backgroundColor = chartColours
            }
          }

          // Add custom label below the chart instead of using chart.js label features.
          var label = '<span>' + data['datasets'][0]['label'] + '</span>' + '<h6>' + data['labels'].join(', ') + '</h6>'
          target.find('div .text-center').append(label)

          var ctx = target.find('canvas').get(0).getContext('2d')

          new Chart(ctx, { // eslint-disable-line no-new
            type: 'doughnut',
            data: data,
            options: {
              cutoutPercentage: 80,
              responsive: true,
              legend: {
                display: false
              },
              animation: {
                animateScale: true,
                animateRotate: true
              },
              tooltips: {
                callbacks: {
                  label: function (tooltipItem, data) {
                    var allData = data.datasets[tooltipItem.datasetIndex].data
                    var tooltipLabel = data.labels[tooltipItem.index]
                    var tooltipData = allData[tooltipItem.index]
                    var total = 0
                    for (var i in allData) {
                      total += allData[i]
                    }
                    var tooltipPercentage = (tooltipData / total) * 100
                    return tooltipLabel + ': ' + utils.thousandsSeparator(tooltipData) +
                      ' (' + utils.formatAmount(tooltipPercentage) + '%)'
                  }
                }
              }
            }
          })
        },

        error: function (xhr, errmsg, err) {
          messages.error('Error rendering ' + name + ' - ' + xhr.status + ': ' + err, false)
        }
      }).then(function () {
        // Hide loading spinner and show the statcard and chart.
        target.children(':first').removeClass('d-flex').addClass('d-none')
        target.children('.invisible').removeClass('invisible')
      })
    }
  }

  return dashboardOverview
})); // eslint-disable-line semi
