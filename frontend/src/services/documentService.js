import api from "./api";


export const getAllDocuments = () =>
    api.get("/documents");


export const getByCategory = (category) =>
    api.get(`/documents/category/${category}`);


export const getCount = () =>
    api.get("/documents/count");


export const uploadDocument = (formData) =>
    api.post(
        "/documents/upload",
        formData,
        {
            headers:{
                "Content-Type":"multipart/form-data"
            }
        }
    );


export const deleteDocument = (id) =>
    api.delete(`/documents/${id}`);


export const uploadMultilingualDocument = (formData) =>
    api.post(
        "/multilingual-documents/upload",
        formData,
        {
            headers: {
                "Content-Type": "multipart/form-data",
            },
        }
    );


export const getDocumentStatus = (id) =>
    api.get(`/multilingual-documents/${id}/status`);


export const getDocumentEntities = (id, entityType) =>
    api.get(`/multilingual-documents/${id}/entities`, {
        params: entityType ? { entity_type: entityType } : undefined,
    });


export const getDocumentMetadata = (id) =>
    api.get(`/multilingual-documents/${id}/metadata`);


export const correctDocumentMetadata = (id, corrections) =>
    api.patch(`/multilingual-documents/${id}/metadata`, corrections);


export const reprocessMultilingualDocument = (id, enableOcr = true) => {
    const formData = new FormData();
    formData.append("enable_ocr", String(enableOcr));
    return api.post(`/multilingual-documents/${id}/reprocess`, formData);
};