import SwiftUI
import MapKit

struct MapSelectorView: NSViewRepresentable {
    @Binding var bounds: GeoBounds

    func makeCoordinator() -> Coordinator {
        Coordinator(bounds: $bounds)
    }

    func makeNSView(context: Context) -> MKMapView {
        let map = MKMapView()
        map.delegate = context.coordinator
        map.mapType = .standard
        map.showsCompass = true
        map.showsScale = true
        map.setRegion(
            MKCoordinateRegion(
                center: bounds.center,
                span: MKCoordinateSpan(
                    latitudeDelta: max(0.05, bounds.north - bounds.south),
                    longitudeDelta: max(0.05, abs(bounds.east - bounds.west))
                )
            ),
            animated: false
        )
        return map
    }

    func updateNSView(_ map: MKMapView, context: Context) {
        context.coordinator.bounds = $bounds
    }

    final class Coordinator: NSObject, MKMapViewDelegate {
        var bounds: Binding<GeoBounds>

        init(bounds: Binding<GeoBounds>) {
            self.bounds = bounds
        }

        func mapView(_ mapView: MKMapView, regionDidChangeAnimated animated: Bool) {
            let selection = mapView.bounds.insetBy(dx: 54, dy: 54)
            let topLeft = mapView.convert(
                CGPoint(x: selection.minX, y: selection.minY),
                toCoordinateFrom: mapView
            )
            let bottomRight = mapView.convert(
                CGPoint(x: selection.maxX, y: selection.maxY),
                toCoordinateFrom: mapView
            )
            let updated = GeoBounds(
                north: min(85.05112878, topLeft.latitude),
                south: max(-85.05112878, bottomRight.latitude),
                east: normalizedLongitude(bottomRight.longitude),
                west: normalizedLongitude(topLeft.longitude)
            )
            DispatchQueue.main.async {
                self.bounds.wrappedValue = updated
            }
        }

        private func normalizedLongitude(_ value: Double) -> Double {
            var result = value
            while result > 180 { result -= 360 }
            while result < -180 { result += 360 }
            return result
        }
    }
}
