import AVFoundation
import ImageIO
import PhotosUI
import SwiftUI
import UIKit
import UniformTypeIdentifiers

enum EvidenceImage {
    static func prepare(_ data: Data) throws -> Data {
        guard data.count <= 40 * 1_024 * 1_024,
              let source = CGImageSourceCreateWithData(data as CFData, nil),
              let image = CGImageSourceCreateThumbnailAtIndex(source, 0, [
                kCGImageSourceCreateThumbnailFromImageAlways: true,
                kCGImageSourceCreateThumbnailWithTransform: true,
                kCGImageSourceThumbnailMaxPixelSize: 2_048,
              ] as CFDictionary) else { throw APIError.unsupported }

        for quality in [0.86, 0.72, 0.58] {
            let output = NSMutableData()
            guard let destination = CGImageDestinationCreateWithData(output as CFMutableData, UTType.jpeg.identifier as CFString, 1, nil) else {
                throw APIError.unsupported
            }
            CGImageDestinationAddImage(destination, image, [kCGImageDestinationLossyCompressionQuality: quality] as CFDictionary)
            if CGImageDestinationFinalize(destination), output.length <= EvidenceUpload.maximumBytes {
                return output as Data
            }
        }
        throw APIError.tooLarge
    }
}

struct EvidenceList: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let activity: WorkItem
    let canUpload: Bool

    var body: some View {
        OperationList(model: model, api: api, path: "/api/actividades/\(activity.id)/evidencias/", label: "Evidencias") { (evidence: Evidence) in
            NavigationLink {
                EvidenceDetail(model: model, api: api, id: evidence.id, canResend: canUpload)
            } label: {
                VStack(alignment: .leading) {
                    Text(evidence.texto_tarea).font(.headline)
                    Text(evidence.estado.capitalized)
                }
            }
        }
        .toolbar {
            if canUpload {
                ToolbarItem(placement: .navigationBarTrailing) {
                    NavigationLink {
                        EvidenceCapture(model: model, api: api, activity: activity)
                    } label: { Label("Adjuntar evidencia", systemImage: "camera") }
                }
            }
        }
    }
}

struct EvidenceDetail: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let id: Int
    var canResend = false
    @State private var evidence: Evidence?
    @State private var photo: UIImage?
    @StateObject private var state = OperationState()

    var body: some View {
        List {
            OperationFeedback(state: state)
            if let evidence {
                LabeledContent("Tarea", value: evidence.texto_tarea)
                LabeledContent("Estado", value: evidence.estado.capitalized)
                if !evidence.observacion.isEmpty { LabeledContent("Observación", value: evidence.observacion) }
                if let photo {
                    Image(uiImage: photo).resizable().scaledToFit().accessibilityLabel("Fotografía de la evidencia")
                } else {
                    Button("Ver fotografía privada") {
                        state.start(model) {
                            let bytes = try await api.photo(evidence)
                            guard let image = UIImage(data: bytes) else { throw APIError.unsupported }
                            photo = image
                        }
                    }
                    .disabled(state.busy)
                }
                if canResend && evidence.estado == "antecedentes" {
                    Button("Reenviar a revisión") {
                        state.start(model) {
                            self.evidence = try await api.write("/api/evidencias/\(id)/reenviar/",
                                payload: EmptyInput(), as: Evidence.self)
                        }
                    }
                    .disabled(state.busy)
                }
            } else if state.error != nil {
                Button("Reintentar", action: load)
            }
        }
        .navigationTitle("Evidencia")
        .onAppear(perform: load)
        .onDisappear { state.cancel(); photo = nil }
    }

    private func load() { state.start(model) { evidence = try await api.get("/api/evidencias/\(id)/") } }
}

struct EvidenceCapture: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let activity: WorkItem
    @State private var jpeg: Data?
    @State private var item: PhotosPickerItem?
    @State private var showCamera = false
    @State private var showConfirmation = false
    @State private var showReset = false
    @State private var task = ""
    @State private var pending: EvidenceUpload?
    @State private var confirmed: Evidence?
    @StateObject private var state = OperationState()

    var body: some View {
        Form {
            OperationFeedback(state: state)
            if let confirmed {
                Label("Evidencia confirmada por el SGR", systemImage: "checkmark.circle")
                NavigationLink("Consultar evidencia") {
                    EvidenceDetail(model: model, api: api, id: confirmed.id)
                }
            } else {
                Section("Tarea") {
                    Menu("Seleccionar tarea realizada") {
                        ForEach(activity.tareas.filter(\.realizada)) { row in
                            Button(row.descripcion) { task = row.descripcion }
                        }
                    }
                    .disabled(pending != nil || !activity.tareas.contains(where: \.realizada))
                    TextField("Tarea que acredita la fotografía", text: $task)
                        .disabled(pending != nil)
                    FieldFeedback(state: state, field: "texto_tarea")
                }
                Section("Fotografía") {
                    if let jpeg, let photo = UIImage(data: jpeg) {
                        Image(uiImage: photo).resizable().scaledToFit().accessibilityLabel("Vista previa de la evidencia")
                    }
                    if pending == nil {
                        #if DEBUG
                        if ProcessInfo.processInfo.arguments.contains("--ios-qa-foto") {
                            Button("Seleccionar fotografía sintética", action: selectTestPhoto)
                        }
                        #endif
                        Button("Abrir cámara", action: chooseCamera).disabled(state.busy)
                        PhotosPicker(selection: $item, matching: .images) { Text("Elegir de la galería") }
                            .disabled(state.busy)
                        Button("Confirmar envío") { showConfirmation = true }
                            .disabled(state.busy || jpeg == nil || task.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || task.count > 280)
                    } else {
                        Button("Reintentar mismo envío", action: send).disabled(state.busy)
                        Button("Preparar otra carga") { showReset = true }.disabled(state.busy)
                    }
                    if state.busy { Button("Cancelar operación", action: state.cancel) }
                }
            }
        }
        .navigationTitle("Adjuntar evidencia")
        .confirmationDialog("¿Enviar esta fotografía?", isPresented: $showConfirmation) {
            Button("Enviar evidencia", action: send)
        }
        .confirmationDialog("¿Descartar este intento?", isPresented: $showReset) {
            Button("Descartar intento actual", role: .destructive) { pending = nil; jpeg = nil; item = nil }
        } message: {
            Text("Consulta el listado de evidencias si se perdió la conexión durante el envío.")
        }
        .onChange(of: item) { selection in
            guard let selection else { return }
            state.start(model) {
                guard let data = try await selection.loadTransferable(type: Data.self) else { throw APIError.unsupported }
                let prepared = try await Task.detached(priority: .userInitiated) { try EvidenceImage.prepare(data) }.value
                try Task.checkCancellation()
                jpeg = prepared
            }
        }
        .sheet(isPresented: $showCamera) {
            NativeCamera { image in
                showCamera = false
                guard let image else { return }
                state.start(model) {
                    let size = image.size
                    guard size.width > 0, size.height > 0 else { throw APIError.unsupported }
                    let ratio = min(1, 2_048 / max(size.width, size.height))
                    let target = CGSize(width: size.width * ratio, height: size.height * ratio)
                    let format = UIGraphicsImageRendererFormat()
                    format.scale = 1
                    let normalized = UIGraphicsImageRenderer(size: target, format: format)
                        .jpegData(withCompressionQuality: 0.83) { _ in image.draw(in: CGRect(origin: .zero, size: target)) }
                    jpeg = try EvidenceImage.prepare(normalized)
                }
            }
        }
        .onDisappear {
            // UIKit may signal disappearance during the camera presentation; state stays
            // only in this view, and the session identity removes the entire navigation tree.
            if !showCamera { state.cancel() }
        }
    }

    #if DEBUG
    private func selectTestPhoto() {
        state.start(model) {
            let image = UIGraphicsImageRenderer(size: CGSize(width: 240, height: 160))
                .jpegData(withCompressionQuality: 0.85) { context in
                    UIColor.systemTeal.setFill()
                    context.fill(CGRect(x: 0, y: 0, width: 240, height: 160))
                    UIColor.white.setFill()
                    context.fill(CGRect(x: 80, y: 40, width: 80, height: 80))
                }
            jpeg = try EvidenceImage.prepare(image)
        }
    }
    #endif

    private func chooseCamera() {
        state.start(model) {
            guard UIImagePickerController.isSourceTypeAvailable(.camera) else { throw APIError.cameraUnavailable }
            let permitted: Bool
            switch AVCaptureDevice.authorizationStatus(for: .video) {
            case .authorized: permitted = true
            case .notDetermined: permitted = await AVCaptureDevice.requestAccess(for: .video)
            default: permitted = false
            }
            guard permitted else { throw APIError.cameraDenied }
            try Task.checkCancellation()
            showCamera = true
        }
    }

    private func send() {
        state.start(model) {
            if pending == nil, let jpeg { pending = EvidenceUpload(task: task, jpeg: jpeg) }
            guard let pending else { return }
            confirmed = try await api.sendEvidence(activity: activity.id, pending)
            self.pending = nil
            jpeg = nil
            item = nil
            model.invalidateIndicators()
        }
    }
}

private struct NativeCamera: UIViewControllerRepresentable {
    let complete: (UIImage?) -> Void

    func makeCoordinator() -> Coordinator { Coordinator(complete: complete) }

    func makeUIViewController(context: Context) -> UIImagePickerController {
        let controller = UIImagePickerController()
        controller.sourceType = .camera
        controller.mediaTypes = [UTType.image.identifier]
        controller.delegate = context.coordinator
        return controller
    }

    func updateUIViewController(_ uiViewController: UIImagePickerController, context: Context) {}

    final class Coordinator: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let complete: (UIImage?) -> Void
        init(complete: @escaping (UIImage?) -> Void) { self.complete = complete }
        func imagePickerControllerDidCancel(_ picker: UIImagePickerController) { complete(nil) }
        func imagePickerController(_ picker: UIImagePickerController,
                                   didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            complete(info[.originalImage] as? UIImage)
        }
    }
}
